from lib4 import *
import math

def find_box(sc):
    """
    Identify the toy box. It's likely a 'tray' or the largest 'block'.
    """
    tray = sc.find('tray')
    if tray:
        return tray
    blocks = sc.all('block')
    if blocks:
        # The box is roughly 8cm square (radius ~4cm), whereas the toy is ~2.5cm.
        largest_block = max(blocks, key=lambda b: b.radius if b.radius else 0)
        if largest_block.radius > 0.03:
            return largest_block
    return None

def find_toy(sc, exclude=()):
    """
    Identify the toy block: a small block.
    """
    blocks = sc.all('block')
    # Use id() to avoid NumPy array comparison issues in the list.
    exclude_ids = [id(e) for e in exclude]
    candidates = [b for b in blocks if id(b) not in exclude_ids]
    if not candidates:
        return None
    # The toy is the smallest block among candidates.
    smallest_block = min(candidates, key=lambda b: b.radius if b.radius else 1.0)
    if smallest_block.radius < 0.03:
        return smallest_block
    return None

def run(r, sk, **options):
    """
    Task: Remove the lid from a toy box, put a toy block into the box, and put the lid back on.
    Constraints: Box must not move more than 15mm or turn more than 8deg.
    """

    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc0 = see(r)
        lid0 = sc0.find('lid')
        box0 = find_box(sc0)
        toy0 = find_toy(sc0, exclude=[box0] if box0 else [])
        
        if lid0 is None or toy0 is None:
            return s.fail('perception')
        
        # Remember box center in case perception fluctuates
        box_center_init = box0.center if box0 else lid0.center

    # 2. Remove Lid
    with step(r, 'remove_lid') as s:
        # Place lid aside far from the toy to avoid occlusion or collision.
        # try different distances to ensure reachability and clearance.
        dest_lid_aside = None
        for d in [0.18, 0.15, 0.12]:
            # place_aside handles reachability and scene clearance
            dest_lid_aside = place_aside(r, lid0, dist=d, scene=sc0, clear_r=0.05)
            if dest_lid_aside:
                break
        
        if dest_lid_aside is None:
            return s.fail('perception')
        
        held_lid, why = pick_for(r, lid0, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # 3. Put Toy Block in the Box
    with step(r, 'put_block') as s:
        sc1 = see(r)
        box1 = find_box(sc1)
        toy1 = find_toy(sc1, exclude=[box1] if box1 else [])
        
        if toy1 is None:
            # If toy is not seen now, use the initial detection (it might be slightly occluded)
            toy1 = toy0
            
        if box1 is None:
            # Use fallback coordinates if box is not seen
            dest_block = place_at(box_center_init, z=0.004, hover=0.08, descent_speed=0.01)
        elif box1.kind == 'tray':
            # Library's place_in is robust for containers
            dest_block = place_in(box1, toy1, floor=0.004, clear_over=0.04, descent_speed=0.01)
        else:
            # Box is a 'block' - treat as a generic placement target
            dest_block = place_at(box1.center, z=0.004, hover=0.08, descent_speed=0.01)
        
        held_block, why = pick_for(r, toy1, dest_block, at='mid', retries=2)
        if held_block is None:
            return s.fail(why)
        
        # Use compliant=True to prevent pushing the box if the block hits the rim
        why = put(r, held_block, dest_block, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    # 4. Replace Lid
    with step(r, 'replace_lid') as s:
        sc2 = see(r)
        lid = sc2.find('lid')
        box2 = find_box(sc2)
        
        if lid is None:
            # Lid might be seen as a block after being placed aside
            blocks2 = sc2.all('block')
            if not blocks2:
                return s.fail('perception')
            # Lid is the largest block remaining (toy is in box)
            lid = max(blocks2, key=lambda b: b.radius if b.radius else 0)
            lid.kind = 'lid'
        
        if box2 is None:
            # Fallback: align with initial center and a default azimuth
            dest_lid_back = place_at(box_center_init, z=0.04, hover=0.08, 
                                     orient=('axis', 0.0), descent_speed=0.005)
        else:
            # Lid must align with box azimuth to fit the skirt into the opening.
            # depth=0.007 accounts for the skirt hanging below the lid plate.
            dest_lid_back = place_on(box2, lid, depth=0.007, clear_over=0.04, 
                                     orient=('axis', box2.az), descent_speed=0.005)
        
        held_lid, why = pick_for(r, lid, dest_lid_back, retries=2)
        if held_lid is None:
            # Since lid is square, try 90-degree rotation if the first grasp fails
            if box2:
                dest_lid_alt = place_on(box2, lid, depth=0.007, clear_over=0.04, 
                                        orient=('axis', box2.az + math.pi/2), descent_speed=0.005)
            else:
                dest_lid_alt = place_at(box_center_init, z=0.04, hover=0.08, 
                                        orient=('axis', math.pi/2), descent_speed=0.005)
            held_lid, why = pick_for(r, lid, dest_lid_alt, retries=2)
            if held_lid is None:
                return s.fail(why)
            dest_lid_back = dest_lid_alt
        
        # Compliant=True is critical for the skirt to slide into the box opening without moving the box.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.6)
        if why:
            return s.fail(why)

    return None

