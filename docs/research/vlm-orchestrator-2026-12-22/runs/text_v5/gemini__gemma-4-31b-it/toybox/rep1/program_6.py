from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside.
    2. Place the toy block inside the box.
    3. Put the lid back on, aligned with the box, without dragging the box.
    """

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if not lid:
            # If the lid is seen as a block, it might be the largest one
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            # The lid is typically the largest block if not identified as 'lid'
            lid = max(blocks, key=lambda p: p.length)
        
        # Place lid aside.
        # A distance of 0.15m should be safe.
        dest_lid_aside = place_aside(r, lid, dist=0.15, scene=sc)
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        # Pick for the place aside. For 'lid' kind, it picks the knob.
        held_lid, why = pick_for(r, lid, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place the Toy Block into the Box ---
    with step(r, 'place_block') as s:
        sc = see(r)
        
        # The box could be seen as a 'tray' or a 'block'.
        tray = sc.find('tray')
        blocks = sc.all('block')
        
        if tray:
            box = tray
        elif blocks:
            # The box is the largest remaining block.
            box = max(blocks, key=lambda p: p.length)
        else:
            return s.fail('perception')
        
        # The toy block is the smallest block that isn't the box and isn't the lid.
        # We identify the lid by its proximity to where we put it.
        candidates = [b for b in blocks if b != box]
        if dest_lid_aside:
            # Exclude blocks too close to the 'aside' location (the lid).
            candidates = [b for b in candidates if np.linalg.norm(np.array(b.center) - np.array(dest_lid_aside.xy)) > 0.05]
        
        # If no candidates after filtering, fall back to the smallest block that isn't the box.
        if not candidates:
            candidates = [b for b in blocks if b != box]
            
        if not candidates:
            return s.fail('perception')
        
        toy_block = min(candidates, key=lambda p: p.length)
        
        # Place the block inside the box.
        if box.kind == 'tray':
            # Floor is 4mm (from task description).
            dest_block = place_in(box, toy_block, floor=0.004)
        else:
            # For blocks, look for the top opening.
            openings_list = openings(box)
            if openings_list:
                dest_block = place_in_opening(box, openings_list[0], toy_block, depth=0.01)
            else:
                # Fallback: place at centre.
                dest_block = place_at(box.center, z=0.004, hover=box.top + 0.05)
        
        held_block, why = pick_for(r, toy_block, dest_block, at='mid')
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        
        # Find the lid again near the aside location.
        lid = sc.find('lid', near=dest_lid_aside.xy, within=0.1)
        if lid is None:
            lid = sc.find('block', near=dest_lid_aside.xy, within=0.1)
        
        # Find the box again.
        tray = sc.find('tray')
        blocks = sc.all('block')
        if tray:
            box = tray
        elif blocks:
            box = max(blocks, key=lambda p: p.length)
        else:
            return s.fail('perception')
            
        if lid is None:
            return s.fail('perception')
        
        # Determine box orientation for alignment.
        box_yaw = 0.0
        if box.box:
            box_yaw = box.box.yaw
        elif box.axis is not None:
            box_yaw = math.atan2(box.axis[1], box.axis[0])
            
        # The lid must be aligned with the box to fit.
        # We use 'faces' only if the lid is seen as a block or has a box record.
        # 'lid' kind doesn't support 'faces' unless it also has a box fit.
        orient = None
        if lid.kind == 'block' or lid.box is not None:
            orient = ('faces', box_yaw)
        
        dest_lid_back = place_on(box, lid, orient=orient)
        
        # Pick the lid (pick_for on 'lid' picks the knob).
        held_lid, why = pick_for(r, lid, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # Use compliant=True so the skirt slides into the box without shifting it.
        why = put(r, held_lid, dest_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None
