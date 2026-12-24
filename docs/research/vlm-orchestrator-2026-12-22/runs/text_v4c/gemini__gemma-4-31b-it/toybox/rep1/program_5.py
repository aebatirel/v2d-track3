import numpy as np
import math
from lib4 import *

def run(r, sk, **options):
    """
    Task: Put a toy block inside a toy box and replace the lid.
    The lid must be removed first, the block placed inside, and the lid replaced
    without dragging the box.
    """

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            # The lid is typically the largest part at the start
            all_parts = sc.all()
            if not all_parts:
                return s.fail('perception')
            lid = max(all_parts, key=lambda p: p.radius)
            s.note(f"Lid not found by kind, using largest part: {lid.kind}")

        # Find a reachable and clear spot for the lid
        dest_lid_aside = None
        for dist in [0.08, 0.10, 0.06]:
            dest_lid_aside = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.03)
            if dest_lid_aside:
                break
        
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        held_lid, why = pick_for(r, lid, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Put the Toy Block in the Box ---
    with step(r, 'put_block') as s:
        sc = see(r)
        # Identify the box and the toy block
        # The lid was moved, so exclude it if it's still seen.
        lid_part = sc.find('lid')
        others = [p for p in sc.all() if p != lid_part]
        
        if len(others) < 2:
            # In some scenes, perception might fail to see the toy block.
            # Try to see again just in case.
            sc = see(r)
            lid_part = sc.find('lid')
            others = [p for p in sc.all() if p != lid_part]
            if len(others) < 2:
                return s.fail('perception')
        
        # The box is significantly larger than the toy block.
        sorted_others = sorted(others, key=lambda p: p.radius, reverse=True)
        box = sorted_others[0]
        toy_block = sorted_others[-1]
        
        # Target: center of the box. 
        # z=0.01 is comfortably below the rim (~0.04m) but avoids the absolute floor (0.004m)
        # to reduce 'later_unreachable' IK failures.
        # Use a more conservative hover to ensure we clear the rim.
        dest_toy = place_at(
            box.center, 
            z=0.01, 
            hover=box.top + 0.02, 
            clear=[(box.center, box.radius, box.top)]
        )
        
        # Grasp the toy block at the top to keep the arm as high as possible 
        # and avoid colliding with the box walls during the final descent.
        held_toy, why = pick_for(r, toy_block, dest_toy, at='top')
        if held_toy is None:
            return s.fail(why)
        
        why = put(r, held_toy, dest_toy)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        lid_part = sc.find('lid')
        if lid_part is None:
            # If the lid isn't seen as 'lid', look for the one we put aside
            # We know it's a square part with a knob.
            candidates = sc.all()
            # Find the part that isn't the box (box is the largestremaining)
            others = sorted(candidates, key=lambda p: p.radius, reverse=True)
            if len(others) < 2:
                return s.fail('perception')
            # The box is others[0], the lid is others[1]
            lid_part = others[1]
        
        # Re-identify the box to get its current axis (it might have shifted slightly)
        candidates = sc.all()
        box_candidates = [p for p in candidates if p != lid_part]
        if not box_candidates:
            return s.fail('perception')
        box = max(box_candidates, key=lambda p: p.radius)
        
        # The lid must be aligned with the box's axis for the skirt to fit.
        box_az = math.atan2(box.axis[1], box.axis[0])
        
        # place_on: depth=0.007 for the skirt depth.
        # orient=('axis', box_az) aligns the lid's long axis with the box's axis.
        dest_lid_back = place_on(
            box, 
            lid_part, 
            depth=0.007, 
            orient=('axis', box_az)
        )
        
        held_lid, why = pick_for(r, lid_part, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
        
        # compliant=True allows the skirt to slide into the opening, 
        # minimizing the risk of dragging the box.
        why = put(r, held_lid, dest_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None
