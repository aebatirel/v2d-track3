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

    # --- Helper: Scene Identification ---
    def identify_scene(sc):
        """
        Identifies lid, box, and toy block.
        The box is usually a 'tray' or a large 'block'.
        The lid is 'lid'.
        The toy block is a small 'block'.
        """
        lid = sc.find('lid')
        tray = sc.find('tray')
        blocks = sc.all('block')
        
        # The box is either the tray or the largest block
        box = tray
        toy = None
        if box is None and blocks:
            # Sort blocks by size; the largest is likely the box
            sorted_blocks = sorted(blocks, key=lambda b: b.radius if b.radius else 0, reverse=True)
            box = sorted_blocks[0]
            # Any other block is the toy
            if len(sorted_blocks) > 1:
                toy = sorted_blocks[1]
        elif box is not None and blocks:
            # Find the block that isn't the box (if box was a tray, any block is a toy)
            for b in blocks:
                toy = b
                break
                
        return lid, box, toy

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        r.home()
        sc = see(r)
        lid, box, toy = identify_scene(sc)
        if lid is None:
            return s.fail('perception')
        
        # Find a place to put the lid aside. Try smaller distances to ensure reachability.
        dest_lid_aside = None
        for dist in [0.10, 0.08, 0.06]:
            dest_lid_aside = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.03)
            if dest_lid_aside:
                break
        
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        # Pick lid by its knob. Reference point is the plate underside.
        # Lift higher to clear the box.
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
        
        # Determine the destination for the toy.
        # If the box was identified as a 'tray', we can use place_in.
        # If it's a 'block', we use place_at at the box's center and floor height.
        if box.kind == 'tray':
            dest_toy = place_in(box, toy, floor=0.004, clear_over=0.05)
        else:
            # Box is a 'block'. Create a manual place at the bottom.
            # Reference point of toy is its underside (z=0.004).
            # Use the box as an obstacle for the carry.
            dest_toy = place_at(
                box.center, 
                z=0.004, 
                hover=box.top + 0.05, 
                clear=[(box.center, box.radius, box.top)]
            )
        
        # Grasp toy block at mid-height.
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

        # Use the box's azimuth for orientation.
        box_az = box.az if box.az is not None else 0.0
        
        # Lid skirt depth is 7mm (0.007).
        # Use place_on to sit the lid on the box rim.
        # orient=('axis', box_az) aligns the square lid with the square box.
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
        
        # Use compliant=True to let the skirt slide into the opening without moving the box.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None
