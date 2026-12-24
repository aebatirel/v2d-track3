import numpy as np
import math
from lib4 import *

def run(r, sk, **options):
    """
    Task: Put a toy block inside a toy box and replace the lid.
    1. Remove the lid by its knob and place it aside.
    2. Put the toy block into the box.
    3. Replace the lid, aligned with the box, using compliance to avoid moving the box.
    """

    # --- Helper: Robust Identification ---
    def identify_scene(sc):
        """
        Identify the lid, box, and toy block from the scene.
        The box is typically a 'tray' or a large 'block'.
        The lid is always 'lid'.
        The toy block is a small 'block'.
        """
        lid = sc.find('lid')
        box = sc.find('tray')
        blocks = sc.all('block')
        
        # If box not found as tray, the largest block is likely the box
        if box is None and blocks:
            box = max(blocks, key=lambda p: p.radius if p.radius else 0)
        
        # The toy block is the block that is not the box
        toy = None
        for b in blocks:
            if b is not box:
                toy = b
                break
        # If there's only one block and it was identified as the box, 
        # then this logic needs a fallback, but the scene description 
        # says there is a block AND a box.
                
        return lid, box, toy

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        r.home()
        sc = see(r)
        lid, box, toy = identify_scene(sc)
        if lid is None:
            return s.fail('perception')
        
        # Place the lid aside. 0.12m is usually a safe distance for reachability.
        dest_lid_aside = place_aside(r, lid, dist=0.12, scene=sc, clear_r=0.03)
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        # Pick lid by its knob. 
        # The reference point is the plate underside; lift high to clear the box rim.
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
        _, box, toy = identify_scene(sc)
        
        if box is None or toy is None:
            return s.fail('perception')
        
        # Use place_in to identify the box as a container. 
        # Floor is 4mm (0.004) as per task description.
        dest_toy = place_in(box, toy, floor=0.004, clear_over=0.05)
        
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
        # Use place_on with the box as base.
        # Set a slow descent_speed in the Place object to minimize box displacement.
        dest_lid_back = place_on(
            box, 
            lid_part, 
            depth=0.007, 
            orient=('axis', box_az),
            clear_over=0.06, 
            gap=0.0,
            descent_speed=0.01
        )
        
        # Pick the lid by its knob.
        held_lid, why = pick_for(r, lid_part, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
        
        # Use compliant=True to allow the skirt to slide into the opening.
        # We removed descent_speed from put() as it belongs in place_on().
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

