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
    with step(r, 'initial_look') as s:
        sc0 = see(r)
        lid0 = sc0.find('lid')
        if lid0 is None:
            return s.fail('perception')
        
        blocks0 = sc0.all('block')
        if not blocks0:
            return s.fail('perception')
        
        # The toy block is the smallest block (approx 2.5cm)
        toy_block0 = min(blocks0, key=lambda b: b.radius if b.radius else 1.0)

    # 2. Remove Lid
    with step(r, 'remove_lid') as s:
        # Use a smaller distance for place_aside to ensure it stays within the workspace
        dest_lid_aside = place_aside(r, lid0, dist=0.12)
        if dest_lid_aside is None:
            # Try an even smaller distance if 0.12 fails
            dest_lid_aside = place_aside(r, lid0, dist=0.08)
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
        
        # The box is a square (7.2-8.2 cm), so it will likely be identified as a 'block'.
        # It is the largest block in the scene.
        blocks1 = sc1.all('block')
        if not blocks1:
            return s.fail('perception')
        
        # Identify box and toy block among the blocks
        box = max(blocks1, key=lambda b: b.radius if b.radius else 0)
        toy_block = min(blocks1, key=lambda b: b.radius if b.radius else 1.0)
        
        # The box floor is 4mm thick. 
        # Use place_at because the box is a 'block', not a 'tray' (too small for tray definition).
        # We use a higher hover to avoid any potential 'unreachable' issues during the carry.
        dest_block = place_at(box.center, z=0.004, hover=0.12, descent_speed=0.01)

        # Explicitly use at='mid' to ensure a stable grasp on the cube.
        held_block, why = pick_for(r, toy_block, dest_block, at='mid')
        if held_block is None:
            return s.fail(why)
        
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # 4. Replace Lid
    with step(r, 'replace_lid') as s:
        sc2 = see(r)
        
        # Find the lid we put aside.
        lid = sc2.find('lid')
        if lid is None:
            # Search for the block nearest to where we put the lid.
            lid = sc2.find('block', near=dest_lid_aside.xy, within=0.05)
            if lid is None:
                # Fallback: identify by size or distance
                blocks2 = sc2.all('block')
                if not blocks2:
                    return s.fail('perception')
                # The lid is the larger block that isn't the box.
                # We already have the box reference.
                candidates = [b for b in blocks2 if b != box]
                if not candidates:
                    return s.fail('perception')
                lid = max(candidates, key=lambda b: b.radius if b.radius else 0)

        # To fit the skirt, the lid must be aligned with the box's axes.
        # The box is square; its 'axis' (if available) is the principal direction.
        if box.axis is not None:
            box_az = math.atan2(box.axis[1], box.axis[0])
        elif box.az is not None:
            box_az = box.az
        else:
            box_az = 0.0
        
        # Place lid back on the box.
        # depth=0.007 is the skirt depth. orient='axis' aligns the square lid.
        # Use a very slow descent speed to avoid shifting the box.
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
