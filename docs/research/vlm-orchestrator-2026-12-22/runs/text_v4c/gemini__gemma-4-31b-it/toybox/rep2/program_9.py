from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Remove the lid from a toy box, put a toy block into the box, and put the lid back on.
    
    The box is a square, not fixed, and might be seen as a 'block' if it's taller than 4.5 cm.
    The lid is a 'lid' with a knob. The toy block is a small 'block'.
    """

    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc0 = see(r)
        lid0 = sc0.find('lid')
        
        # Identify the box and the toy block.
        # The box is a square block (7-8cm), the toy is a cube (2-3cm).
        blocks0 = sc0.all('block')
        if not blocks0:
            # If the lid is seen as a block, we might need to handle that, 
            # but see() usually categorizes 'lid' correctly.
            if lid0 is None:
                return s.fail('perception')
        
        # The box is the largest block seen.
        # If the lid is on the box, it might be seen as a lid, and the box as a block.
        # We distinguish by size.
        box0 = max(blocks0, key=lambda b: b.radius if b.radius else 0) if blocks0 else None
        # The toy block is the smallest block.
        toy0 = min(blocks0, key=lambda b: b.radius if b.radius else 1.0) if blocks0 else None
        
        if lid0 is None or box0 is None or toy0 is None:
            # Fallback: the lid might be the largest object if the box isn't seen as a block.
            # But based on the task, the box is there.
            return s.fail('perception')

        box_center_init = box0.center
        box_az_init = box0.az
        box_top_init = box0.top

    # 2. Remove Lid
    with step(r, 'remove_lid') as s:
        # Try several distances for place_aside to ensure we find a reachable spot.
        # Small clear_r to avoid perception failures in tight workspaces.
        dest_lid_aside = None
        for d in [0.12, 0.15, 0.10, 0.08]:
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
        # Re-detect to update box and toy block positions.
        sc1 = see(r)
        blocks1 = sc1.all('block')
        if not blocks1:
            return s.fail('perception')
        
        # The box is the largest block; the toy is the smallest.
        box1 = max(blocks1, key=lambda b: b.radius if b.radius else 0)
        toy1 = min(blocks1, key=lambda b: b.radius if b.radius else 1.0)
        
        # Use a slightly lower hover height (0.07m) to avoid 'later_unreachable' errors
        # which happen when the target pose is reachable but the carry path is not.
        dest_block = place_at(box1.center, z=0.004, hover=0.07, descent_speed=0.01)

        held_block, why = pick_for(r, toy1, dest_block, at='mid', retries=3)
        if held_block is None:
            return s.fail(why)
        
        # Compliant=True prevents dragging the box if the alignment is slightly off.
        why = put(r, held_block, dest_block, compliant=True)
        if why:
            return s.fail(why)

    # 4. Replace Lid
    with step(r, 'replace_lid') as s:
        sc2 = see(r)
        lid = sc2.find('lid')
        if lid is None:
            # The lid might be seen as a block now that it's flat on the table.
            blocks2 = sc2.all('block')
            if not blocks2:
                return s.fail('perception')
            # The lid is the largest block (the toy block is already in the box).
            lid = max(blocks2, key=lambda b: b.radius if b.radius else 0)
            lid.kind = 'lid'

        # Identify box again to get current center and azimuth.
        blocks2 = sc2.all('block')
        # The box is the largest remaining block if the lid is categorized as lid.
        # Otherwise, we use the one that matches the box's size.
        box2 = max(blocks2, key=lambda b: b.radius if b.radius else 0) if lid.kind == 'lid' else \
               max([b for b in blocks2 if b != lid], key=lambda b: b.radius if b.radius else 0, default=None)
        
        if box2 is None:
            return s.fail('perception')

        # The lid's reference point is the plate underside.
        # Placing it at box2.top puts the plate on the rim.
        # We use a lower hover and a slow descent for the skirt to fit.
        dest_lid_back = place_at(box2.center, z=box2.top, hover=0.07, 
                                 orient=('axis', box2.az), descent_speed=0.005)
        
        held_lid, why = pick_for(r, lid, dest_lid_back, retries=3)
        if held_lid is None:
            return s.fail(why)
        
        # compliant=True and longer wait help the lid settle on the rim.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.6)
        if why:
            return s.fail(why)

    return None

