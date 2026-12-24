from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Remove the lid from a toy box, put a toy block into the box, and put the lid back on.
    
    Constraints:
    - The box is not fixed; avoid dragging it.
    - The lid must be aligned with the box for the skirt to fit.
    - The lid must be picked by its knob (kind='lid').
    """

    # 1. Initial Look
    with step(r, 'initial_look') as s:
        sc0 = see(r)
        lid0 = sc0.find('lid')
        if lid0 is None:
            # Try to find the lid as a block if perception failed
            blocks = sc0.all('block')
            if not blocks:
                return s.fail('perception')
            # The lid is the largest object (besides maybe the box if the box were a block)
            # In the start, the lid is on the box.
            lid0 = max(blocks, key=lambda b: b.radius if b.radius else 0)
            lid0.kind = 'lid' # Force kind so pick_for uses the knob
        
        # Identify the toy block: it's the smallest 'block' on the table.
        blocks0 = sc0.all('block')
        if not blocks0:
            return s.fail('perception')
        
        toy_block0 = min(blocks0, key=lambda b: b.radius if b.radius else 1.0)
        
        # Store box properties from the lid's initial pose
        box_center = lid0.center
        box_az = lid0.az

    # 2. Remove Lid
    with step(r, 'remove_lid') as s:
        # Place the lid far away and ensure the spot is clear of the toy block.
        # clear_r=0.05 prevents placing the lid on or very near the toy block.
        dest_lid_aside = place_aside(r, lid0, dist=0.15, scene=sc0, clear_r=0.05)
        if dest_lid_aside is None:
            dest_lid_aside = place_aside(r, lid0, dist=0.10, scene=sc0, clear_r=0.05)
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
        # Re-detect to account for any shifts.
        sc1 = see(r)
        blocks1 = sc1.all('block')
        if not blocks1:
            return s.fail('perception')
        
        # The toy block is the smallest block.
        toy_block = min(blocks1, key=lambda b: b.radius if b.radius else 1.0)

        # To avoid pushing the box, use a high hover and a slow, compliant descent.
        # Box floor is approx 4mm.
        dest_block = place_at(box_center, z=0.004, hover=0.1, descent_speed=0.01)

        held_block, why = pick_for(r, toy_block, dest_block, at='mid', retries=3)
        if held_block is None:
            return s.fail(why)
        
        # Compliant=True allows the block to settle without pushing the box if slightly off.
        why = put(r, held_block, dest_block, compliant=True)
        if why:
            return s.fail(why)

    # 4. Replace Lid
    with step(r, 'replace_lid') as s:
        sc2 = see(r)
        # Find the lid again. It must be recognized as 'lid' for the knob grasp.
        lid = sc2.find('lid')
        if lid is None:
            blocks2 = sc2.all('block')
            if not blocks2:
                return s.fail('perception')
            # The lid is the largest block remaining.
            lid = max(blocks2, key=lambda b: b.radius if b.radius else 0)
            lid.kind = 'lid'

        # Box rim is 4.0-4.8 cm. Target z=0.044.
        # Align lid axis with box azimuth for the skirt to fit.
        dest_lid_back = place_at(box_center, z=0.044, hover=0.1, 
                                 orient=('axis', box_az), descent_speed=0.005)
        
        held_lid, why = pick_for(r, lid, dest_lid_back, retries=3)
        if held_lid is None:
            return s.fail(why)
        
        # Use compliant=True and a longer wait to ensure the lid seats properly.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.6)
        if why:
            return s.fail(why)

    return None

