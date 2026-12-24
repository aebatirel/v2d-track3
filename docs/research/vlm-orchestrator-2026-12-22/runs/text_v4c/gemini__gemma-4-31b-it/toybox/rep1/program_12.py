import numpy as np
import math
from lib4 import *

def run(r, sk, **options):
    """
    Task: Put a toy block inside a toy box and replace the lid.
    1. Remove the lid by its knob and place it aside.
    2. Put the toy block that lies on the table into the box.
    3. Replace the lid, aligned with the box, using compliance to avoid shifting.
    """

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        r.home()
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            # Fallback: search for a part with a knob or a large flat part
            all_p = sc.all()
            if not all_p:
                return s.fail('perception')
            lid = max(all_p, key=lambda p: p.radius if p.radius else 0)
            if lid.kind != 'lid':
                s.note(f"Lid not found by kind, using largest part: {lid.kind}")

        # Try to place the lid aside. A distance of 10-12 cm usually keeps it 
        # clear of the block and box while remaining reachable.
        dest_lid_aside = None
        for dist in [0.1, 0.12, 0.08]:
            dest_lid_aside = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.03)
            if dest_lid_aside:
                break
        
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        # Pick the lid by its knob. lift=0.04 ensures the skirt clears the box rim.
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
        
        # The box is often detected as a 'tray' or a 'block'.
        # We find the largest part that is likely to be the box.
        box = sc.find('tray')
        if box is None:
            blocks = sc.all('block')
            if blocks:
                box = max(blocks, key=lambda p: p.radius if p.radius else 0)
        
        if box is None:
            return s.fail('perception')
        
        # The toy block is a smaller 'block'.
        toy_block = None
        all_blocks = sc.all('block')
        for b in all_blocks:
            if b != box:
                toy_block = b
                break
        
        if toy_block is None:
            # Final fallback: find the smallest part that isn't the box.
            all_p = sc.all()
            others = [p for p in all_p if p != box]
            if not others:
                return s.fail('perception')
            toy_block = min(others, key=lambda p: p.radius if p.radius else 0)
        
        # Place the toy block at the center of the box.
        # Floor height is 4mm (0.004). Hover high to clear box walls.
        dest_toy = place_at(box.center, z=0.004, hover=0.07)
        
        # Grasp the toy block at mid-height. Use track_max=0.01 for a small cube.
        held_toy, why = pick_for(r, toy_block, dest_toy, at='mid', track_max=0.01, lift=0.03)
        if held_toy is None:
            return s.fail(why)
        
        why = put(r, held_toy, dest_toy)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        r.home()
        sc = see(r)
        
        # Re-identify box and lid.
        box = sc.find('tray')
        if box is None:
            blocks = sc.all('block')
            if blocks:
                box = max(blocks, key=lambda p: p.radius if p.radius else 0)
        
        lid_part = sc.find('lid')
        if lid_part is None:
            # If not found as 'lid', look for the part we put aside.
            all_p = sc.all()
            # Box is usually largest; lid is typically next largest.
            sorted_p = sorted(all_p, key=lambda p: p.radius if p.radius else 0, reverse=True)
            if len(sorted_p) > 1:
                lid_part = sorted_p[1] if sorted_p[0] == box else sorted_p[0]
            else:
                return s.fail('perception')
        
        if box is None:
            return s.fail('perception')

        # The lid must align with the box's axis to fit the skirt.
        # If box is a tray, we use its az (azimuth). If it's a block, we use box.axis.
        if hasattr(box, 'axis') and box.axis is not None:
            box_az = math.atan2(box.axis[1], box.axis[0])
        else:
            box_az = box.az
        
        # Lid skirt depth is 7mm (0.007).
        # orient=('axis', box_az) aligns the square lid with the square box.
        dest_lid_back = place_on(
            box, 
            lid_part, 
            depth=0.007, 
            orient=('axis', box_az),
            clear_over=0.05, 
            gap=0.0
        )
        
        # Pick the lid by its knob.
        held_lid, why = pick_for(r, lid_part, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
        
        # Use compliant=True to let the skirt self-align with the opening 
        # and avoid pushing the box across the table.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

