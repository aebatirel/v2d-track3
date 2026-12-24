import numpy as np
import math
from lib4 import *

def run(r, sk, **options):
    """
    Task: Put a toy block inside a toy box and replace the lid.
    1. Remove the lid by its knob and place it aside.
    2. Put the toy block into the box.
    3. Replace the lid, aligned with the box, using compliance.
    """

    # --- Helper: Robust Identification ---
    def identify_scene(sc):
        """
        Identify the lid, box, and toy block from the scene.
        The box is typically a 'tray' or a large 'block'.
        The lid is 'lid'.
        The toy block is a small 'block'.
        """
        parts = sc.all()
        if not parts:
            return None, None, None
        
        # Sort parts by size (radius/length)
        sorted_parts = sorted(parts, key=lambda p: p.radius if p.radius else 0, reverse=True)
        
        lid = sc.find('lid')
        box = sc.find('tray')
        
        # If box not found as tray, it's the largest block
        if box is None:
            blocks = sc.all('block')
            if blocks:
                box = max(blocks, key=lambda p: p.radius if p.radius else 0)
        
        # If lid not found by kind, it's the largest part that isn't the box
        if lid is None:
            for p in sorted_parts:
                if p is not box:
                    lid = p
                    break
        
        # The toy block is the smallest part that isn't the box or the lid
        toy = None
        for p in reversed(sorted_parts):
            if p is not box and p is not lid:
                toy = p
                break
                
        return lid, box, toy

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        r.home()
        sc = see(r)
        lid, box, toy = identify_scene(sc)
        if lid is None:
            return s.fail('perception')
        
        # Place the lid aside. Start with a modest distance to ensure reachability.
        dest_lid_aside = None
        for dist in [0.1, 0.12, 0.08]:
            dest_lid_aside = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.03)
            if dest_lid_aside:
                break
        
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        # Pick lid by its knob. Higher lift to clear box rim.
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
        lid, box, toy = identify_scene(sc)
        
        if box is None or toy is None:
            return s.fail('perception')
        
        # Place the toy block at the center of the box.
        # Floor is 4mm (0.004). Hover high (8cm) to clear box walls.
        dest_toy = place_at(box.center, z=0.004, hover=0.08)
        
        # Grasp the toy block at mid-height.
        held_toy, why = pick_for(r, toy, dest_toy, at='mid', lift=0.04)
        if held_toy is None:
            return s.fail(why)
        
        why = put(r, held_toy, dest_toy)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        r.home()
        sc = see(r)
        lid_part, box, _ = identify_scene(sc)
        
        if box is None or lid_part is None:
            return s.fail('perception')

        # Align the square lid with the square box's azimuth.
        box_az = box.az if box.az is not None else 0.0
        
        # Lid skirt depth is 7mm (0.007). Reference point is the plate underside.
        # We use place_on with the box as base.
        dest_lid_back = place_on(
            box, 
            lid_part, 
            depth=0.007, 
            orient=('axis', box_az),
            clear_over=0.06, 
            gap=0.0
        )
        
        # Pick the lid by its knob.
        held_lid, why = pick_for(r, lid_part, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
        
        # Use compliant=True to let the skirt slide into the opening.
        # Slow descent speed to avoid knocking the box.
        why = put(r, held_lid, dest_lid_back, compliant=True, descent_speed=0.01, wait=0.5)
        if why:
            return s.fail(why)

    return None
