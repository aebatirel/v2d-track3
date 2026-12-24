from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Remove the lid from a toy box, put a toy block into the box, and put the lid back on.
    
    Challenges:
    - The box is not always detected as a separate 'block' by see() after the lid is removed.
    - The box is not a 'tray' (too small) or 'cup' (square rim).
    - The box is not fixed; we must avoid dragging it.
    - The lid must be aligned precisely with the box for the skirt to fit.
    """

    # 1. Initial Look
    with step(r, 'initial_look') as s:
        sc0 = see(r)
        lid0 = sc0.find('lid')
        if lid0 is None:
            return s.fail('perception')
        
        # The toy block is the only other object on the table at the start (besides the box/lid)
        blocks0 = sc0.all('block')
        if not blocks0:
            return s.fail('perception')
        
        # The toy block is the smallest block
        toy_block0 = min(blocks0, key=lambda b: b.radius if b.radius else 1.0)
        
        # Since the lid is on the box, lid0's center and az represent the box
        box_center = lid0.center
        box_az = lid0.az

    # 2. Remove Lid
    with step(r, 'remove_lid') as s:
        # Place the lid aside, staying within workspace
        dest_lid_aside = place_aside(r, lid0, dist=0.10)
        if dest_lid_aside is None:
            dest_lid_aside = place_aside(r, lid0, dist=0.07)
            if dest_lid_aside is None:
                return s.fail('perception')
        
        # Pick the lid by its knob
        held_lid, why = pick_for(r, lid0, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # 3. Put Toy Block in the Box
    with step(r, 'put_block') as s:
        # We use the stored box_center since the box might not be detected as a part
        # Floor height is 4mm (thick floor).
        # Lower hover height (0.06m) to avoid 'unreachable' issues.
        dest_block = place_at(box_center, z=0.004, hover=0.06, descent_speed=0.01)

        # Re-detect toy block in case it moved slightly
        sc1 = see(r)
        blocks1 = sc1.all('block')
        if not blocks1:
            return s.fail('perception')
        
        # The toy block is the smallest one (the lid aside is much larger)
        toy_block = min(blocks1, key=lambda b: b.radius if b.radius else 1.0)

        held_block, why = pick_for(r, toy_block, dest_block, at='mid')
        if held_block is None:
            return s.fail(why)
        
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # 4. Replace Lid
    with step(r, 'replace_lid') as s:
        sc2 = see(r)
        lid = sc2.find('lid')
        if lid is None:
            # Fallback: find the lid among the blocks (it's the largest)
            blocks2 = sc2.all('block')
            if not blocks2:
                return s.fail('perception')
            lid = max(blocks2, key=lambda b: b.radius if b.radius else 0)

        # The box height is 4.0-4.8 cm. 
        # We want the lid's reference point (underside of plate) at the rim.
        # z=0.044 is a good estimate for the rim height.
        # The lid is square; aligning its axis with the box's azimuth fits the skirt.
        dest_lid_back = place_at(box_center, z=0.044, hover=0.08, 
                                 orient=('axis', box_az), descent_speed=0.005)
        
        held_lid, why = pick_for(r, lid, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
        
        # Use compliant=True to let the lid's skirt guide into the opening
        # and prevent the box from shifting during the set-down.
        why = put(r, held_lid, dest_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None

