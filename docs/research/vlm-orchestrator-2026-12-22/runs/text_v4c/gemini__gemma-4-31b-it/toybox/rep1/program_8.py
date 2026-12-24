import numpy as np
import math
from lib4 import *

def run(r, sk, **options):
    """
    Task: Put a toy block inside a toy box and replace the lid.
    Steps:
    1. Remove the lid by its knob and place it aside.
    2. Identify the toy block and the box from the remaining parts.
    3. Place the toy block inside the box.
    4. Replace the lid, aligned with the box's orientation, using compliance.
    """

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        r.home()
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            # Fallback: the lid is typically the largest roundish or square object at the start
            all_parts = sc.all()
            if not all_parts:
                return s.fail('perception')
            lid = max(all_parts, key=lambda p: p.radius)
            s.note(f"Lid not found by kind, using largest part: {lid.kind}")

        # Find a spot to place the lid so it doesn't interfere with the box or block
        dest_lid_aside = None
        for dist in [0.12, 0.10, 0.08]:
            dest_lid_aside = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.03)
            if dest_lid_aside:
                break
        
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        # Use a higher lift to ensure the lid is clear of the box rim to avoid dragging
        held_lid, why = pick_for(r, lid, dest_lid_aside, lift=0.03)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Put the Toy Block in the Box ---
    with step(r, 'put_block') as s:
        r.home()
        # Look for the toy block and the box
        sc = see(r)
        all_p = sc.all()
        
        # We expect at least the box and the toy block
        if len(all_p) < 2:
            # Try one more look in case of a glitch
            sc = see(r)
            all_p = sc.all()
            if len(all_p) < 2:
                return s.fail('perception')
        
        # The box is significantly larger than the toy block.
        # Sort all seen parts by radius descending.
        sorted_parts = sorted(all_p, key=lambda p: p.radius, reverse=True)
        box = sorted_parts[0]
        toy_block = sorted_parts[-1] # Smallest part is the block
        
        # target: center of the box.
        # z=0.004 is the floor thickness of the box.
        # Removing the 'clear' obstacle from place_at helps avoid 'later_unreachable' 
        # by simplifying the reachability check for the pick_for grasp.
        dest_toy = place_at(
            box.center, 
            z=0.004, 
            hover=box.top + 0.05
        )
        
        # Grasp the toy block at mid-height for stability.
        held_toy, why = pick_for(r, toy_block, dest_toy, at='mid', close_s=0.4)
        if held_toy is None:
            return s.fail(why)
        
        why = put(r, held_toy, dest_toy)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        r.home()
        sc = see(r)
        
        # Identify lid and box again
        all_p = sc.all()
        if len(all_p) < 2:
            return s.fail('perception')
        
        # Box is largest, lid is usually next largest
        sorted_p = sorted(all_p, key=lambda p: p.radius, reverse=True)
        box = sorted_p[0]
        # Find the lid among remaining parts
        lid_part = None
        for p in sorted_p[1:]:
            if p.kind == 'lid' or p.radius > 0.04:
                lid_part = p
                break
        if lid_part is None:
            lid_part = sorted_p[1]
        
        # The lid must align with the box's square orientation.
        # box.axis is the unit vector along one of its sides.
        box_az = math.atan2(box.axis[1], box.axis[0])
        
        # depth=0.007 is the skirt depth.
        # orient=('axis', box_az) aligns the lid's square axis with the box's.
        dest_lid_back = place_on(
            box, 
            lid_part, 
            depth=0.007, 
            orient=('axis', box_az),
            clear_over=0.03
        )
        
        held_lid, why = pick_for(r, lid_part, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
        
        # compliant=True is essential for the lid's skirt to find its way into the box
        # without pushing the box and causing a 'box_moved' failure.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None
