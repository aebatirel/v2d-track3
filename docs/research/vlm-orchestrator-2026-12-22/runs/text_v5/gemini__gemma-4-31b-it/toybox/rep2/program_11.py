from lib5 import *
import numpy as np

def find_task_parts(sc):
    """
    Helper to identify the lid, box, and toy block from a scene.
    Lid is ~8.6cm, Box is ~8cm, Toy Block is ~2.5cm.
    """
    lid = sc.find('lid')
    box = sc.find('tray')
    
    all_blocks = sc.all('block')
    # Sort blocks by size descending
    sorted_blocks = sorted(all_blocks, key=lambda b: b.length, reverse=True)
    
    # If lid wasn't found by kind, it's the largest block
    if lid is None:
        if not sorted_blocks:
            return None, None, None
        lid = sorted_blocks[0]
        sorted_blocks = sorted_blocks[1:]
        
    # If box wasn't found by kind, it's the largest remaining block
    if box is None:
        if not sorted_blocks:
            return lid, None, None
        box = sorted_blocks[0]
        sorted_blocks = sorted_blocks[1:]
        
    # The toy block is the smallest remaining block
    toy = None
    if sorted_blocks:
        toy = min(sorted_blocks, key=lambda b: b.length)
        
    return lid, box, toy

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside.
    2. Put the toy block into the box.
    3. Replace the lid, ensuring it's aligned and the box doesn't move.
    """

    # --- Phase 1: Remove Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid, box, toy = find_task_parts(sc)
        if lid is None:
            return s.fail('perception')

        # Find a reachable spot for the lid
        place_lid_aside = None
        for d in [0.1, 0.08, 0.12, 0.06, 0.05]:
            place_lid_aside = place_aside(r, lid, dist=d, scene=sc, clear_r=0.02)
            if place_lid_aside is not None:
                break
        
        if place_lid_aside is None:
            return s.fail('unreachable')
            
        held_lid, why = pick_for(r, lid, place_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place Block in Box ---
    with step(r, 'block_in_box') as s:
        sc = see(r)
        lid, box, toy = find_task_parts(sc)
        
        # Retry seeing if the toy block is missing (as happened in some test runs)
        if toy is None:
            sc = see(r)
            lid, box, toy = find_task_parts(sc)
            
        if box is None or toy is None:
            return s.fail('perception')

        # Goal: Put block in box.
        # Box is roughly 8cm square, floor 4mm thick.
        if box.kind == 'tray':
            dest_block = place_in(box, toy, floor=0.004)
        else:
            # If seen as a block, we use place_at and specify a high hover to clear walls
            dest_block = place_at(
                box.center, 
                z=0.004, 
                hover=box.top + 0.05,
                clear=[(box.center, box.radius, box.top)]
            )
        
        held_block, why = pick_for(r, toy, dest_block)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        lid, box, toy = find_task_parts(sc)
        
        if lid is None or box is None:
            return s.fail('perception')
        
        # Alignment: Lid must be aligned with the box to sit level (within 4 deg).
        # Find box azimuth.
        orient_goal = None
        if box.kind == 'block' and box.box is not None:
            yaw = box.box.yaw
            # Only use 'faces' if the lid also has a box record to avoid ValueError
            if lid.box is not None:
                orient_goal = ('faces', yaw)
        elif box.kind == 'tray':
            # Use tray's axis for yaw
            yaw = np.arctan2(box.axis[1], box.axis[0])
            if lid.box is not None:
                orient_goal = ('faces', yaw)
        
        # Lid has a skirt 7mm deep. Use depth=0.007.
        # We use place_on and put(..., compliant=True) to avoid moving the box.
        place_lid_back = place_on(
            box, 
            lid, 
            depth=0.007, 
            orient=orient_goal
        )
        
        held_lid, why = pick_for(r, lid, place_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # compliant=True allows the skirt to slide into the box opening without pushing the box.
        why = put(r, held_lid, place_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None

