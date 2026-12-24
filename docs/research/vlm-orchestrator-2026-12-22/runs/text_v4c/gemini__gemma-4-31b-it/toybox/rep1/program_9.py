import numpy as np
import math
from lib4 import *

def run(r, sk, **options):
    """
    Task: Put a toy block inside a toy box and replace the lid.
    Steps:
    1. Remove the lid by its knob and place it far aside to avoid merging with the box in perception.
    2. Identify the toy block and the box. The box is the larger block-like part.
    3. Place the toy block inside the box.
    4. Replace the lid, aligned with the box's orientation, using compliance.
    """

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        r.home()
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            # Fallback: the lid is usually the largest roundish or square object at the start
            all_parts = sc.all()
            if not all_parts:
                return s.fail('perception')
            lid = max(all_parts, key=lambda p: p.radius)
            s.note(f"Lid not found by kind, using largest part: {lid.kind}")

        # Place the lid far away (0.2m) to ensure it doesn't get merged with the box
        # during later perception phases, which previously caused 'later_unreachable'.
        dest_lid_aside = None
        for dist in [0.20, 0.15, 0.10]:
            dest_lid_aside = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.05)
            if dest_lid_aside:
                break
        
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        # Lift the lid high enough to avoid dragging the box
        held_lid, why = pick_for(r, lid, dest_lid_aside, lift=0.04)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Put the Toy Block in the Box ---
    with step(r, 'put_block') as s:
        r.home()
        sc = see(r)
        all_p = sc.all()
        
        # We need the box and the toy block.
        if len(all_p) < 2:
            # Try a second look if something was missed
            sc = see(r)
            all_p = sc.all()
            if len(all_p) < 2:
                return s.fail('perception')
        
        # Box is the larger 'block', toy block is the smaller 'block'.
        # We sort by radius to distinguish them.
        sorted_parts = sorted(all_p, key=lambda p: p.radius, reverse=True)
        box = sorted_parts[0]
        toy_block = sorted_parts[-1]
        
        # Place the toy block at the center of the box.
        # z=0.004 is the estimated floor thickness of the box.
        # We use a standard place_at; the library handles the hover.
        dest_toy = place_at(box.center, z=0.004)
        
        # Grasp the toy block at mid-height.
        held_toy, why = pick_for(r, toy_block, dest_toy, at='mid')
        if held_toy is None:
            return s.fail(why)
        
        why = put(r, held_toy, dest_toy)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        r.home()
        sc = see(r)
        
        # Identify the box and the lid again.
        all_p = sc.all()
        if len(all_p) < 2:
            return s.fail('perception')
        
        # Box is usually the largest remaining part.
        sorted_p = sorted(all_p, key=lambda p: p.radius, reverse=True)
        box = sorted_p[0]
        
        # Find the lid (the second largest part, or one explicitly identified as 'lid').
        lid_part = None
        for p in sorted_p:
            if p.kind == 'lid':
                lid_part = p
                break
        if lid_part is None:
            # The lid was placed aside, so it should be one of the larger parts.
            # Filter out the box (sorted_p[0]) and pick the next largest.
            lid_part = sorted_p[1] if len(sorted_p) > 1 else None
            
        if lid_part is None:
            return s.fail('perception')
        
        # Align the lid with the box.
        # box.axis is the unit vector along one of its square sides.
        box_az = math.atan2(box.axis[1], box.axis[0])
        
        # The lid has a skirt (depth 7mm) that must fit into the opening.
        # orient=('axis', box_az) aligns the square lid with the square box.
        dest_lid_back = place_on(
            box, 
            lid_part, 
            depth=0.007, 
            orient=('axis', box_az),
            clear_over=0.04,
            gap=0.0
        )
        
        held_lid, why = pick_for(r, lid_part, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
        
        # Use compliant=True to allow the skirt to slide into the box without 
        # shifting the box (which would trigger 'box_moved').
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

