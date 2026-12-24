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
            # Fallback: the lid is likely the largest part at the start
            all_parts = sc.all()
            if not all_parts:
                return s.fail('perception')
            lid = max(all_parts, key=lambda p: p.radius)
            s.note(f"Lid not found by kind, using largest part: {lid.kind}")

        # We move the lid significantly further away (dist=0.20) to prevent the 
        # perception system from merging the lid and the box into one 'block' 
        # during subsequent looks.
        dest_lid_aside = None
        for dist in [0.20, 0.15, 0.10]:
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
        # The box and toy block are often both identified as 'block'.
        # The toy block is the smallest, the box is the largest.
        blocks = sc.all('block')
        tray = sc.find('tray')
        
        # Combine all potential box/block candidates
        candidates = blocks + ([tray] if tray else [])
        if len(candidates) < 2:
            # Try one more look in case of noise
            sc = see(r)
            blocks = sc.all('block')
            tray = sc.find('tray')
            candidates = blocks + ([tray] if tray else [])
            if len(candidates) < 2:
                return s.fail('perception')
        
        # Sort candidates by size (radius)
        sorted_parts = sorted(candidates, key=lambda p: p.radius)
        toy_block = sorted_parts[0]
        box = sorted_parts[-1]
        
        # Target: center of the box.
        # Use a safe hover height (box.top + 0.03) and clear the box as an obstacle
        # to avoid hitting the rim and dragging the box.
        dest_toy = place_at(
            box.center, 
            z=0.01, 
            hover=box.top + 0.03, 
            clear=[(box.center, box.radius, box.top)]
        )
        
        # Grasp the toy block at the top to maximize clearance from the box walls.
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
            # If the lid isn't seen as 'lid', find the part with the smallest radius
            # that is not the box.
            candidates = sc.all()
            if not candidates:
                return s.fail('perception')
            # The box is the largest remaining block/tray
            sorted_cand = sorted(candidates, key=lambda p: p.radius, reverse=True)
            if len(sorted_cand) < 2:
                return s.fail('perception')
            lid_part = sorted_cand[1]
        
        # Re-identify the box to get its current position and orientation.
        box_candidates = [p for p in sc.all() if p != lid_part]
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
        # which is critical to avoid dragging the box.
        why = put(r, held_lid, dest_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None
