from lib4 import *
import math

def find_box(sc):
    """
    Find the box: it's usually a tray or the largest block.
    """
    tray = sc.find('tray')
    if tray:
        return tray
    blocks = sc.all('block')
    if blocks:
        # The box is roughly 8cm square, whereas the toy is ~2.5cm.
        largest_block = max(blocks, key=lambda b: b.radius if b.radius else 0)
        if largest_block.radius > 0.03:
            return largest_block
    return None

def find_toy(sc, exclude=()):
    """
    Find the toy block: a small block.
    """
    blocks = sc.all('block')
    # Filter out any parts we want to exclude (like the box if it's a block)
    candidates = [b for b in blocks if b not in exclude]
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
    The box is not fixed, so we must avoid dragging it.
    """

    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc0 = see(r)
        lid0 = sc0.find('lid')
        # Identify box to exclude it from toy search
        box0 = find_box(sc0)
        toy0 = find_toy(sc0, exclude=[box0] if box0 else [])
        
        if lid0 is None or toy0 is None:
            return s.fail('perception')
        
        # Reference for box location if later perception fails
        box_center_init = box0.center if box0 else lid0.center

    # 2. Remove Lid
    with step(r, 'remove_lid') as s:
        # Find a reachable place to put the lid aside.
        dest_lid_aside = None
        for d in [0.12, 0.15, 0.10]:
            dest_lid_aside = place_aside(r, lid0, dist=d, scene=sc0, clear_r=0.03)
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
            return s.fail('perception')

        if box1 is None:
            # Fallback: place at the known center
            dest_block = place_at(box_center_init, z=0.004, hover=0.07, descent_speed=0.01)
        elif box1.kind == 'tray':
            # Box is a tray, use place_in
            dest_block = place_in(box1, toy1, floor=0.004, clear_over=0.04, descent_speed=0.01)
        else:
            # Box is a block, place_in might fail; use place_at
            dest_block = place_at(box1.center, z=0.004, hover=0.07, descent_speed=0.01)
        
        held_block, why = pick_for(r, toy1, dest_block, at='mid', retries=3)
        if held_block is None:
            return s.fail(why)
        
        # Compliant=True to avoid dragging the box if the alignment is slightly off.
        why = put(r, held_block, dest_block, compliant=True)
        if why:
            return s.fail(why)

    # 4. Replace Lid
    with step(r, 'replace_lid') as s:
        sc2 = see(r)
        lid = sc2.find('lid')
        box2 = find_box(sc2)
        
        if lid is None:
            # Lid might be seen as a block now
            blocks2 = sc2.all('block')
            if not blocks2:
                return s.fail('perception')
            # The lid is the larger remaining block (toy is inside).
            lid = max(blocks2, key=lambda b: b.radius if b.radius else 0)
            lid.kind = 'lid'
        
        if box2 is None:
            # Fallback for box
            dest_lid_back = place_at(box_center_init, z=0.044, hover=0.07, 
                                     orient=('axis', 0.0), descent_speed=0.005)
        else:
            # Use place_on. Lid has a 7mm skirt, so depth=0.007.
            # Must align with box.az to fit the skirt into the opening.
            dest_lid_back = place_on(box2, lid, depth=0.007, clear_over=0.04, 
                                     orient=('axis', box2.az), descent_speed=0.005)
        
        # Attempt to pick the lid for the destination.
        held_lid, why = pick_for(r, lid, dest_lid_back, retries=3)
        if held_lid is None:
            # Alternative orientation (90 deg) as the lid is square.
            if box2:
                dest_lid_alt = place_on(box2, lid, depth=0.007, clear_over=0.04, 
                                        orient=('axis', box2.az + math.pi/2), descent_speed=0.005)
            else:
                dest_lid_alt = place_at(box_center_init, z=0.044, hover=0.07, 
                                        orient=('axis', math.pi/2), descent_speed=0.005)
            held_lid, why = pick_for(r, lid, dest_lid_alt, retries=3)
            if held_lid is None:
                return s.fail(why)
            dest_lid_back = dest_lid_alt
        
        # Compliant=True helps the lid slide into the box opening.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.6)
        if why:
            return s.fail(why)

    return None
