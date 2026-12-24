from lib5 import *
import numpy as np

def get_lid(sc, exclude=()):
    """Identify the lid. Usually 'lid', but might be seen as a 'block' when aside."""
    lid = sc.find('lid', exclude=exclude)
    if lid:
        return lid
    # If not found as 'lid', look for a block with size ~8-9cm
    blocks = sc.all('block')
    blocks = [b for b in blocks if b not in exclude]
    for b in sorted(blocks, key=lambda x: x.length, reverse=True):
        if 0.07 < b.length < 0.11:
            return b
    return None

def get_box(sc, exclude=()):
    """Identify the box. Usually 'tray', but might be seen as a 'block'."""
    box = sc.find('tray', exclude=exclude)
    if box:
        return box
    blocks = sc.all('block')
    blocks = [b for b in blocks if b not in exclude]
    # Box is typically the larger remaining block
    sorted_blocks = sorted(blocks, key=lambda x: x.length, reverse=True)
    for b in sorted_blocks:
        if 0.06 < b.length < 0.10:
            return b
    return sorted_blocks[0] if sorted_blocks else None

def get_toy(sc, exclude=()):
    """Identify the toy cube. The smallest block."""
    blocks = sc.all('block')
    blocks = [b for b in blocks if b not in exclude]
    sorted_blocks = sorted(blocks, key=lambda x: x.length)
    for b in sorted_blocks:
        if 0.01 < b.length < 0.04:
            return b
    return sorted_blocks[0] if sorted_blocks else None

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
        lid = get_lid(sc)
        box = get_box(sc, exclude=[lid])
        toy = get_toy(sc, exclude=[lid, box])
        
        if lid is None:
            return s.fail('perception')

        # Find a reachable spot for the lid. 
        # Keeping it closer to the base (0.1m) helps with reachability later.
        place_lid_aside = None
        for d in [0.1, 0.12, 0.08]:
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
        # Identify box and toy. Lid is now aside.
        box = get_box(sc)
        toy = get_toy(sc, exclude=[box])
        
        if box is None or toy is None:
            return s.fail('perception')

        # Place in box. Use a tight floor and clear_over to avoid reachability issues.
        if box.kind == 'tray':
            dest_block = place_in(box, toy, floor=0.004, clear_over=0.015)
        else:
            # If box is seen as a block, we target its center.
            dest_block = place_at(
                box.center, 
                z=0.004, 
                hover=box.top + 0.02,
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
        lid = get_lid(sc)
        box = get_box(sc, exclude=[lid])
        
        if lid is None or box is None:
            return s.fail('perception')
        
        # Orientation: The lid must align with the box's sides.
        orient_goal = None
        if box.kind == 'block' and box.box is not None:
            yaw = box.box.yaw
            orient_goal = ('faces', yaw)
        elif box.kind == 'tray':
            # For a tray, the axis is the long side. 
            # The side normal is at axis + pi/2.
            yaw = np.arctan2(box.axis[0], -box.axis[1])
            orient_goal = ('faces', yaw)
        
        # depth=0.007 is the length of the lid's skirt.
        # Reducing clear_over helps prevent 'unreachable' errors at the edge of the workspace.
        place_lid_back = place_on(
            box, 
            lid, 
            depth=0.007, 
            orient=orient_goal,
            clear_over=0.01
        )
        
        held_lid, why = pick_for(r, lid, place_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # Use compliant descent to ensure it seats without pushing the box.
        # Descent speed is slightly lowered for stability.
        place_lid_back.descent_speed = 0.01
        why = put(r, held_lid, place_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None
