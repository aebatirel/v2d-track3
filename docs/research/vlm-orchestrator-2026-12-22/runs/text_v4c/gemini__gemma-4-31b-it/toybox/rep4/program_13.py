from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put a toy block in a toy box and put the lid back on.
    
    Strategy:
    1. Remove the lid by picking its knob and placing it in a safe, reachable area.
    2. Locate the box and the toy block.
    3. Pick the toy block and place it into the box using a compliant descent to avoid moving the box.
    4. Pick the lid and place it back on the box, aligning it with the box's azimuth.
    """

    def identify_scene(sc):
        """
        Identify the box, the toy block, and the lid.
        - The lid is usually identified as 'lid'.
        - The box is either identified as a 'tray' or is the largest 'block' remaining.
        - The toy block is the smallest 'block' remaining.
        """
        lid = sc.find('lid')
        
        # Box: preferred 'tray', otherwise the largest 'block' that isn't the lid
        box = sc.find('tray')
        if box is None:
            all_blocks = sc.all('block')
            candidates = [b for b in all_blocks if b is not lid]
            if candidates:
                box = max(candidates, key=lambda b: b.radius)
        
        # Toy: the smallest 'block' that isn't the box or the lid
        toy = None
        all_blocks = sc.all('block')
        candidates = [b for b in all_blocks if b is not box and b is not lid]
        if candidates:
            toy = min(candidates, key=lambda b: b.radius)
            
        return box, toy, lid

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        r.home()
        sc = see(r)
        box, toy, lid = identify_scene(sc)
        
        if lid is None:
            return s.fail('perception')

        # Place the lid at a safe, reachable spot away from the box.
        # The box is roughly in front (-35 to +5 deg), so we place the lid at ~135 deg.
        target_xy = [0.18 * math.cos(3 * math.pi / 4), 0.18 * math.sin(3 * math.pi / 4)]
        place_lid_aside = place_at(target_xy, z=0.0, hover=0.08)
        
        # Use 'top' to grasp the knob.
        held_lid, why = pick_for(r, lid, place_lid_aside, at='top', retries=2)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Put Toy Block in Box ---
    with step(r, 'put_block_in_box') as s:
        r.home()
        sc = see(r)
        box, toy, lid = identify_scene(sc)
        
        if box is None or toy is None:
            return s.fail('perception')
        
        # The target is the center of the box. 
        # We use a higher hover to ensure we don't hit the rim and move the box.
        # Floor height is 4mm.
        dest_block = place_at(box.center, z=0.004, hover=0.12, descent_speed=0.01)
        
        # Pick the toy block.
        held_block, why = pick_for(r, toy, dest_block, at='mid', retries=2)
        if held_block is None:
            return s.fail(why)
            
        # Compliant=True helps the block slide in without pushing the box.
        why = put(r, held_block, dest_block, compliant=True)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        r.home()
        sc = see(r)
        box, toy, lid = identify_scene(sc)
        
        if lid is None or box is None:
            return s.fail('perception')
        
        # The lid must align with the box's azimuth to seat the skirt.
        # depth=0.007 is the skirt depth.
        # orient=('axis', box.az) aligns the square lid axis with the box axis.
        place_lid_on = place_on(
            box, 
            lid, 
            depth=0.007, 
            gap=0.0, 
            orient=('axis', box.az), 
            descent_speed=0.01
        )
        
        held_lid, why = pick_for(r, lid, place_lid_on, at='top', retries=2)
        if held_lid is None:
            return s.fail(why)
            
        # Use compliance to ensure the skirt seats correctly without moving the box.
        why = put(r, held_lid, place_lid_on, wait=0.4, compliant=True)
        if why:
            return s.fail(why)

    return None

