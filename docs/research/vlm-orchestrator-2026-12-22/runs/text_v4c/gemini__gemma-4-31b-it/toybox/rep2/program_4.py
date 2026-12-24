from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Remove the lid from a toy box, put a toy block into the box, and put the lid back on.
    Constraints: 
    - Box must not move > 15mm or turn > 8deg.
    - Lid must be aligned with the box to fit the skirt (square alignment).
    - The toy block must be placed inside the box.
    """

    # 1. Initial look: Find the lid and the toy block
    # The box is likely hidden under the lid at the start.
    with step(r, 'initial_look') as s:
        sc0 = see(r)
        lid0 = sc0.find('lid')
        if lid0 is None:
            return s.fail('perception')
        
        # The toy block is a small 'block'.
        blocks0 = sc0.all('block')
        toy_block0 = None
        if blocks0:
            # Toy block is the smallest block (approx 2.5cm)
            toy_block0 = min(blocks0, key=lambda b: b.radius if b.radius else 1.0)
        
        if toy_block0 is None:
            return s.fail('perception')

    # 2. Remove Lid
    with step(r, 'remove_lid') as s:
        # Place the lid well aside to avoid it being mistaken for the toy block 
        # or obstructing the box.
        dest_lid_aside = place_aside(r, lid0, dist=0.20)
        if dest_lid_aside is None:
            return s.fail('perception')
        
        # Pick the lid by its knob.
        held_lid, why = pick_for(r, lid0, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # 3. Put Toy Block in the Box
    with step(r, 'put_block') as s:
        # Look again to find the box now that the lid is gone.
        sc1 = see(r)
        
        # The box is typically seen as a 'tray'.
        box = sc1.find('tray')
        if box is None:
            # If not identified as a tray, it's the largest block that isn't the toy block.
            blocks1 = sc1.all('block')
            candidates = [b for b in blocks1 if b.radius > 0.03]
            if not candidates:
                return s.fail('perception')
            box = max(candidates, key=lambda b: b.radius if b.radius else 0)

        # Identify the toy block. If it disappeared (occlusion/merging), use the first look's data.
        toy_block = sc1.find('block', near=toy_block0.center, within=0.05)
        if toy_block is None:
            toy_block = toy_block0
            
        # Target for the block: in the box.
        # The box floor is 4mm thick.
        if box.kind == 'tray':
            dest_block = place_in(box, toy_block, floor=0.004, descent_speed=0.01)
        else:
            # Fallback: place at the center, below the rim (box.top).
            dest_block = place_at(box.center, z=0.004, hover=box.top + 0.05, descent_speed=0.01)

        # Grasp the block for the destination.
        held_block, why = pick_for(r, toy_block, dest_block)
        if held_block is None:
            return s.fail(why)
        
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # 4. Replace Lid
    with step(r, 'replace_lid') as s:
        sc2 = see(r)
        
        # Find the lid we put aside. It might be 'lid' or 'block'.
        lid = sc2.find('lid')
        if lid is None:
            # Use the known position from place_aside.
            lid = sc2.find('block', near=dest_lid_aside.xy, within=0.05)
            if lid is None:
                # Last resort: the block furthest from the box.
                blocks2 = sc2.all('block')
                if not blocks2:
                    return s.fail('perception')
                lid = max(blocks2, key=lambda b: math.dist(b.center, box.center) if box else 0)

        # To fit the skirt, the lid must be aligned with the box's axes.
        if box.axis is not None:
            box_az = math.atan2(box.axis[1], box.axis[0])
        elif box.az is not None:
            box_az = box.az
        else:
            box_az = 0.0
        
        # Place lid back on the box.
        # depth=0.007 is the skirt depth; orient='axis' aligns the square lid.
        # Very slow descent speed to avoid dragging the box.
        dest_lid_back = place_on(box, lid, depth=0.007, orient=('axis', box_az), descent_speed=0.005)
        
        held_lid, why = pick_for(r, lid, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
        
        # Use compliant=True to allow the lid's skirt to guide itself into the opening
        # and prevent the box from shifting during the set-down.
        why = put(r, held_lid, dest_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None

