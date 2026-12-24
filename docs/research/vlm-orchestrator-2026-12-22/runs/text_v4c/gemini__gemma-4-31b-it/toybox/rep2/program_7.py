from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Remove the lid from a toy box, put a toy block into the box, and put the lid back on.
    
    Constraints:
    - The box is not fixed; we must avoid dragging it.
    - The lid must be aligned precisely with the box for the skirt to fit.
    - The lid must be picked by its knob for reliable grasping (it's too wide for a 'block' grasp).
    """

    # 1. Initial Look
    with step(r, 'initial_look') as s:
        sc0 = see(r)
        lid0 = sc0.find('lid')
        if lid0 is None:
            return s.fail('perception')
        
        # Identify the toy block: it's the small 'block' on the table.
        blocks0 = sc0.all('block')
        if not blocks0:
            return s.fail('perception')
        
        # Use a radius threshold to distinguish the toy block from the box or other objects.
        toy_block0 = None
        for b in blocks0:
            if b.radius and b.radius < 0.04:
                toy_block0 = b
                break
        if toy_block0 is None:
            # Fallback to the smallest block if no one is under 4cm
            toy_block0 = min(blocks0, key=lambda b: b.radius if b.radius else 1.0)
        
        # The lid is on the box, so its center and az represent the box.
        box_center = lid0.center
        box_az = lid0.az

    # 2. Remove Lid
    with step(r, 'remove_lid') as s:
        # Place the lid aside, far enough to not merge with the box in subsequent 'see' calls.
        dest_lid_aside = place_aside(r, lid0, dist=0.12)
        if dest_lid_aside is None:
            dest_lid_aside = place_aside(r, lid0, dist=0.08)
            if dest_lid_aside is None:
                return s.fail('perception')
        
        # Pick the lid by its knob (pick_for uses knob for 'lid' kind).
        held_lid, why = pick_for(r, lid0, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # 3. Put Toy Block in the Box
    with step(r, 'put_block') as s:
        # Re-detect the toy block to account for any movement.
        sc1 = see(r)
        blocks1 = sc1.all('block')
        if not blocks1:
            return s.fail('perception')
        
        toy_block = None
        for b in blocks1:
            if b.radius and b.radius < 0.04:
                toy_block = b
                break
        if toy_block is None:
            toy_block = min(blocks1, key=lambda b: b.radius if b.radius else 1.0)

        # The box floor is 4mm thick.
        # Use a higher hover and slower descent to ensure we don't hit the rim.
        dest_block = place_at(box_center, z=0.004, hover=0.07, descent_speed=0.01)

        held_block, why = pick_for(r, toy_block, dest_block, at='mid', retries=3)
        if held_block is None:
            return s.fail(why)
        
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # 4. Replace Lid
    with step(r, 'replace_lid') as s:
        sc2 = see(r)
        # The lid must be recognized as a 'lid' to be picked by the knob.
        # If it's seen as a 'block', it's likely too wide for a standard block grasp.
        lid = sc2.find('lid')
        if lid is None:
            # Attempt to find it as a block if lid recognition failed.
            blocks2 = sc2.all('block')
            if not blocks2:
                return s.fail('perception')
            # The lid is the largest block remaining on the table.
            lid = max(blocks2, key=lambda b: b.radius if b.radius else 0)
            if lid.radius and lid.radius < 0.04:
                return s.fail('perception') # Only the toy block was found.

        # Box rim height is 4.0-4.8 cm. Use 0.044 as a target for the lid plate underside.
        # We align the lid axis with the box azimuth to ensure the skirt fits.
        dest_lid_back = place_at(box_center, z=0.044, hover=0.08, 
                                 orient=('axis', box_az), descent_speed=0.005)
        
        held_lid, why = pick_for(r, lid, dest_lid_back, retries=3)
        if held_lid is None:
            return s.fail(why)
        
        # Use compliant=True to allow the lid's skirt to guide into the opening.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

