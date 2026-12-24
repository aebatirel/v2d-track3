import numpy as np
import math
from lib4 import *

def run(r, sk, **options):
    """
    Task: Put a toy block inside a toy box and replace the lid.
    1. Remove the lid by its knob and place it aside.
    2. Put the toy block into the box.
    3. Replace the lid, aligned with the box and using compliance to avoid shifting the box.
    """

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        r.home()
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            # Fallback: if 'lid' kind is not detected, use the part with the knob-like radius
            all_parts = sc.all()
            if not all_parts:
                return s.fail('perception')
            # Lid is typically one of the larger objects at the start
            lid = max(all_parts, key=lambda p: p.radius if p.radius else 0)
            if lid.kind != 'lid':
                s.note(f"Lid not found by kind, using largest part: {lid.kind}")

        # Try several distances to find a reachable spot for the lid
        dest_lid_aside = None
        for dist in [0.1, 0.08, 0.12, 0.06]:
            dest_lid_aside = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.05)
            if dest_lid_aside:
                break
        
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        # Use a higher lift to ensure the lid clears the box rim entirely without dragging
        held_lid, why = pick_for(r, lid, dest_lid_aside, lift=0.05)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Put the Toy Block in the Box ---
    with step(r, 'put_block') as s:
        r.home()
        sc = see(r)
        
        # Identify the box and the toy block.
        # Both are likely 'block' kind. The box is much larger than the toy block.
        blocks = sc.all('block')
        if len(blocks) < 2:
            # If one was misidentified as something else, take all parts and sort by size
            blocks = sc.all()
        
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Sort by radius/size to distinguish box (largest) from toy block (smallest)
        sorted_blocks = sorted(blocks, key=lambda p: p.radius if p.radius else 0, reverse=True)
        box = sorted_blocks[0]
        toy_block = sorted_blocks[-1]
        
        # Place the toy block at the center of the box.
        # z=0.004 is the estimated floor thickness of the box.
        dest_toy = place_at(box.center, z=0.004)
        
        # Grasp the toy block at mid-height.
        # Using a slightly larger track_max to avoid grasp_miss on small parts.
        held_toy, why = pick_for(r, toy_block, dest_toy, at='mid', track_max=0.01)
        if held_toy is None:
            return s.fail(why)
        
        why = put(r, held_toy, dest_toy)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        r.home()
        sc = see(r)
        
        # Re-identify the box and the lid.
        # Box is the largest 'block', lid is usually 'lid' kind or second largest part.
        all_p = sc.all()
        if len(all_p) < 2:
            return s.fail('perception')
        
        sorted_p = sorted(all_p, key=lambda p: p.radius if p.radius else 0, reverse=True)
        box = sorted_p[0] # Largest is the box
        
        lid_part = sc.find('lid')
        if lid_part is None:
            # Fallback to the next largest part if 'lid' kind is not detected
            lid_part = sorted_p[1] if len(sorted_p) > 1 else None
            
        if lid_part is None:
            return s.fail('perception')
        
        # Align the lid with the box's square orientation.
        # box.axis provides the direction of one of the box's edges.
        box_az = math.atan2(box.axis[1], box.axis[0])
        
        # The lid has a skirt (depth 7mm) that must fit into the box's opening.
        # depth=0.007 is the skirt depth. orient=('axis', box_az) aligns the square lid.
        dest_lid_back = place_on(
            box, 
            lid_part, 
            depth=0.007, 
            orient=('axis', box_az),
            clear_over=0.05, # Ensure it's high enough to avoid collisions
            gap=0.0
        )
        
        # Pick the lid by its knob to place it back.
        held_lid, why = pick_for(r, lid_part, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
        
        # Use compliant=True to allow the skirt to self-align/slide into the box
        # without pushing the box across the table.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

