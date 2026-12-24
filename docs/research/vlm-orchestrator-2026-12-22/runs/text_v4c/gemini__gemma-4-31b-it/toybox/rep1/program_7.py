import numpy as np
import math
from lib4 import *

def run(r, sk, **options):
    """
    Task: Put a toy block inside a toy box and replace the lid.
    Steps:
    1. Remove lid by its knob, place it aside.
    2. Identify the toy block and the box.
    3. Place the toy block inside the box.
    4. Replace the lid, aligned with the box's orientation.
    """

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        # Ensure arm is home for a clean look
        r.home()
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            # Fallback: search for the largest part if the classifier misses it
            all_parts = sc.all()
            if not all_parts:
                return s.fail('perception')
            lid = max(all_parts, key=lambda p: p.radius)
            s.note(f"Lid not found by kind, using largest part: {lid.kind}")

        # Place lid far enough to avoid merging with box in later perceptions
        dest_lid_aside = None
        for dist in [0.15, 0.12, 0.10]:
            dest_lid_aside = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.03)
            if dest_lid_aside:
                break
        
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        # Use a slightly higher lift to prevent dragging the box during removal
        held_lid, why = pick_for(r, lid, dest_lid_aside, lift=0.025)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Put the Toy Block in the Box ---
    with step(r, 'put_block') as s:
        r.home()
        # Retry look if we don't see both block and box (often both are 'block' or 'tray')
        for _ in range(3):
            sc = see(r)
            candidates = sc.all()
            if len(candidates) >= 2:
                break
        
        if len(sc.all()) < 2:
            return s.fail('perception')
        
        # The toy block is the smallest object; the box is the largest of the remaining.
        # We sort all seen parts by radius.
        sorted_parts = sorted(sc.all(), key=lambda p: p.radius)
        toy_block = sorted_parts[0]
        box = sorted_parts[-1]
        
        # Target: center of the box.
        # z=0.004 is the floor thickness of the box.
        # Hover high above the rim to avoid bumping.
        dest_toy = place_at(
            box.center, 
            z=0.004, 
            hover=box.top + 0.05, 
            clear=[(box.center, box.radius, box.top)]
        )
        
        # Grasp the toy block at 'mid' height for stability and use a tight closure.
        # track_max=0.01 allows for some slight movement of the small block.
        held_toy, why = pick_for(r, toy_block, dest_toy, at='mid', close_s=0.4, track_max=0.01)
        if held_toy is None:
            return s.fail(why)
        
        why = put(r, held_toy, dest_toy)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        r.home()
        sc = see(r)
        # Find the lid (it's now separate from the box)
        lid_part = sc.find('lid')
        if lid_part is None:
            # Lid is usually the second largest part (box is largest)
            candidates = sorted(sc.all(), key=lambda p: p.radius, reverse=True)
            if len(candidates) < 2:
                return s.fail('perception')
            lid_part = candidates[1]
        
        # Identify the box again to ensure current pose/axis
        box_candidates = [p for p in sc.all() if p != lid_part]
        if not box_candidates:
            return s.fail('perception')
        box = max(box_candidates, key=lambda p: p.radius)
        
        # The lid must align with the box's square orientation.
        # box.axis is the unit vector along its side.
        box_az = math.atan2(box.axis[1], box.axis[0])
        
        # depth=0.007 is the skirt depth.
        # orient=('axis', box_az) aligns the lid's long axis with the box's.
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
        
        # compliant=True is critical for the skirt to slide into the box opening
        # without pushing the box across the table.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None
