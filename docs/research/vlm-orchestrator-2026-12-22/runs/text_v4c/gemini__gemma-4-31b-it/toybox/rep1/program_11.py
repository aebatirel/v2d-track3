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
            # Fallback: find the part that looks like a lid (knob/plate)
            all_parts = sc.all()
            if not all_parts:
                return s.fail('perception')
            # Lid is usually the one with a knob or one of the larger ones
            lid = max(all_parts, key=lambda p: p.radius if p.radius else 0)
            if lid.kind != 'lid':
                s.note(f"Lid not found by kind, using largest part: {lid.kind}")

        # The workspace of the SO-101 is roughly 12-25cm.
        # If the lid is at 18cm, a distance of 0.1m (10cm) might put it at 28cm (out of reach).
        # We try smaller distances first to stay within the reachable shell.
        dest_lid_aside = None
        for dist in [0.05, 0.07, 0.08, 0.1]:
            dest_lid_aside = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.03)
            if dest_lid_aside:
                break
        
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        # Pick the lid by its knob. 
        # We use a generous lift to ensure the lid's skirt clears the box walls without dragging.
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
        
        # Box and toy block are both seen as 'block' kind.
        blocks = sc.all('block')
        if len(blocks) < 2:
            # Try all parts if 'block' didn't catch them
            blocks = sc.all()
        
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Sort by radius to distinguish box (largest) from toy block (smallest).
        sorted_blocks = sorted(blocks, key=lambda p: p.radius if p.radius else 0, reverse=True)
        box = sorted_blocks[0]
        toy_block = sorted_blocks[-1]
        
        # Place the toy block at the center of the box.
        # Floor height is 4mm (0.004). Hover height is set high to clear box walls.
        dest_toy = place_at(box.center, z=0.004, hover=0.08)
        
        # Grasp the toy block at mid-height. Small cubes can be tricky; 
        # we use a slightly larger track_max to avoid false 'grasp_miss' due to noise.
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
        all_p = sc.all()
        if len(all_p) < 2:
            return s.fail('perception')
        
        # Box is the largest 'block'
        sorted_p = sorted(all_p, key=lambda p: p.radius if p.radius else 0, reverse=True)
        box = sorted_p[0]
        
        lid_part = sc.find('lid')
        if lid_part is None:
            # Fallback: look for the second largest part (if box is 1st)
            lid_part = sorted_p[1] if len(sorted_p) > 1 else None
            
        if lid_part is None:
            return s.fail('perception')
        
        # The lid's skirt must align with the box's square orientation.
        # box.axis provides the direction of one of the box's edges.
        box_az = math.atan2(box.axis[1], box.axis[0])
        
        # The lid's skirt depth is 7mm (0.007).
        # orient=('axis', box_az) aligns the square lid with the square box.
        dest_lid_back = place_on(
            box, 
            lid_part, 
            depth=0.007, 
            orient=('axis', box_az),
            clear_over=0.04, 
            gap=0.0
        )
        
        # Pick the lid by its knob to place it back.
        held_lid, why = pick_for(r, lid_part, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
        
        # Use compliant=True to allow the skirt to self-align/slide into the box 
        # opening without pushing the box across the table.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None
