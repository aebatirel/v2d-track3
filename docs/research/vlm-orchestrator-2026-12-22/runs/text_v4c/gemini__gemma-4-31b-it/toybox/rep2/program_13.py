from lib4 import *
import math

def find_box(sc, exclude=()):
    """
    Identify the toy box. It's likely a 'tray' or the largest 'block' among remaining parts.
    """
    tray = sc.find('tray')
    if tray:
        return tray
    
    # Filter out excluded parts (like the lid or the toy)
    exclude_ids = [id(e) for e in exclude]
    blocks = [b for b in sc.all('block') if id(b) not in exclude_ids]
    if blocks:
        # Box is roughly 8cm square (radius ~4cm), toy is ~2.5cm.
        largest_block = max(blocks, key=lambda b: b.radius if b.radius else 0)
        if largest_block.radius > 0.03:
            return largest_block
    return None

def find_toy(sc, exclude=()):
    """
    Identify the toy block: the smallest block on the table.
    """
    exclude_ids = [id(e) for e in exclude]
    blocks = [b for b in sc.all('block') if id(b) not in exclude_ids]
    if not blocks:
        return None
    # The toy is the smallest block among candidates.
    smallest_block = min(blocks, key=lambda b: b.radius if b.radius else 1.0)
    if smallest_block.radius < 0.035:
        return smallest_block
    return None

def run(r, sk, **options):
    """
    Task: Remove the lid from a toy box, put a toy block into the box, and put the lid back on.
    Constraints: Box must not move > 15mm or turn > 8deg.
    """

    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc0 = see(r)
        lid0 = sc0.find('lid')
        # The box might be a tray or a block.
        box0 = find_box(sc0, exclude=[lid0] if lid0 else [])
        toy0 = find_toy(sc0, exclude=[box0, lid0] if box0 else [lid0])
        
        if lid0 is None or toy0 is None or box0 is None:
            return s.fail('perception')
        
        box_center_init = box0.center
        box_az_init = box0.az if box0.az is not None else 0.0

    # 2. Remove Lid
    with step(r, 'remove_lid') as s:
        # The lid needs to be moved aside to a reachable location.
        # We try a few distances; if place_aside fails, we try to find a reachable spot.
        dest_lid_aside = None
        for d in [0.14, 0.12, 0.10]:
            dest_lid_aside = place_aside(r, lid0, dist=d, scene=sc0, clear_r=0.05)
            if dest_lid_aside:
                break
        
        if dest_lid_aside is None:
            return s.fail('perception')
        
        # Pick the lid by its knob. pick_for defaults to the knob for 'lid' kind.
        held_lid, why = pick_for(r, lid0, dest_lid_aside, retries=2)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # 3. Put Toy Block in the Box
    with step(r, 'put_block') as s:
        # Look again to update positions after moving the lid.
        sc1 = see(r)
        box1 = find_box(sc1, exclude=[sc1.find('lid')])
        toy1 = find_toy(sc1, exclude=[box1])
        
        if toy1 is None:
            toy1 = toy0 # Fallback to initial perception
        if box1 is None:
            box1 = box0 # Fallback to initial perception
            
        # Use place_in for trays, place_at for blocks.
        if box1.kind == 'tray':
            dest_block = place_in(box1, toy1, floor=0.004, clear_over=0.05, descent_speed=0.015)
        else:
            # Treat the box as a target point. The block fits inside.
            dest_block = place_at(box1.center, z=0.004, hover=0.08, descent_speed=0.015)
        
        # Use 'mid' or 'top' for the block. mid is usually safer for small cubes.
        held_block, why = pick_for(r, toy1, dest_block, at='mid', retries=2)
        if held_block is None:
            return s.fail(why)
        
        # Compliant=True prevents pushing the box if the block hits the rim slightly.
        why = put(r, held_block, dest_block, compliant=True, wait=0.4)
        if why:
            return s.fail(why)

    # 4. Replace Lid
    with step(r, 'replace_lid') as s:
        sc2 = see(r)
        lid2 = sc2.find('lid')
        box2 = find_box(sc2, exclude=[lid2])
        
        if lid2 is None:
            # Lid might be categorized as a 'block' when lying on its side.
            blocks2 = sc2.all('block')
            if not blocks2:
                return s.fail('perception')
            # The lid is the largest remaining block.
            lid2 = max(blocks2, key=lambda b: b.radius if b.radius else 0)
            lid2.kind = 'lid' # Cast it back to lid for place_on logic
        
        if box2 is None:
            box2 = box0 # Fallback
            
        # The lid must be aligned with the box's azimuth for the skirt to fit.
        # Depth=0.007 corresponds to the skirt's depth.
        dest_lid_back = place_on(box2, lid2, depth=0.007, clear_over=0.05, 
                                 orient=('axis', box2.az if box2.az is not None else box_az_init), 
                                 descent_speed=0.01)
        
        held_lid, why = pick_for(r, lid2, dest_lid_back, retries=2)
        if held_lid is None:
            # The lid is square, so it fits every 90 degrees. Try an alternative turn.
            alt_az = (box2.az if box2.az is not None else box_az_init) + math.pi/2
            dest_lid_back = place_on(box2, lid2, depth=0.007, clear_over=0.05, 
                                     orient=('axis', alt_az), descent_speed=0.01)
            held_lid, why = pick_for(r, lid2, dest_lid_back, retries=2)
            if held_lid is None:
                return s.fail(why)
        
        # Compliant descent is critical for the skirt to enter the box without shifting it.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.6)
        if why:
            return s.fail(why)

    return None

