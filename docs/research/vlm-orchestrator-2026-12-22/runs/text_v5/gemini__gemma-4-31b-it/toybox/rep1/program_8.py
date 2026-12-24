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
        # The lid is initially on the box and should be identified as 'lid' (via the knob).
        lid = sc.find('lid')
        if lid is None:
            # Fallback: lid is the largest block that is not the box.
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            # The box is also a block (if not a tray). The lid is usually similar in size to the box.
            # We assume the lid is the one currently 'on' something or specifically identified.
            lid = max(blocks, key=lambda p: p.length)
            
        # Find the box to ensure we don't place the lid on it.
        box = sc.find('tray') or sc.find('block', exclude=[lid])
        
        dest_lid_aside = place_aside(r, lid, dist=0.15, scene=sc)
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        # Pick the lid. If it's 'lid' kind, pick_for uses the knob.
        # Use a slightly tighter close_s for the knob to prevent dropping.
        held_lid, why = pick_for(r, lid, dest_lid_aside, close_s=0.3)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place the Toy Block into the Box ---
    with step(r, 'place_block') as s:
        sc = see(r)
        
        # Robust identification:
        # 1. The box is the largest tray or largest remaining block.
        tray = sc.find('tray')
        blocks = sc.all('block')
        if tray:
            box = tray
        elif blocks:
            box = max(blocks, key=lambda p: p.length)
        else:
            return s.fail('perception')
        
        # 2. The toy block is the smallest block (around 2.5 cm).
        # The lid (aside) is also a block (~8 cm).
        candidates = [b for b in blocks if b != box]
        if not candidates:
            return s.fail('perception')
        
        toy_block = min(candidates, key=lambda p: p.length)
        
        # Define destination inside the box.
        if box.kind == 'tray':
            # Floor height for the box is 4mm.
            dest_block = place_in(box, toy_block, floor=0.004)
        else:
            # If the box is a 'block', look for the top opening.
            openings_list = openings(box)
            if openings_list:
                dest_block = place_in_opening(box, openings_list[0], toy_block, depth=0.01)
            else:
                # Fallback: centre of the box.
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
        
        # Find the box again for alignment.
        tray = sc.find('tray')
        blocks = sc.all('block')
        if tray:
            box = tray
        elif blocks:
            box = max(blocks, key=lambda p: p.length)
        else:
            return s.fail('perception')
            
        # Find the lid again. It might be seen as 'lid' or 'block'.
        lid = sc.find('lid', near=dest_lid_aside.xy, within=0.15)
        if lid is None:
            # Look for a block near the aside position.
            lid_candidates = [b for b in blocks if b != box]
            if lid_candidates:
                lid = min(lid_candidates, key=lambda b: np.linalg.norm(np.array(b.center) - np.array(dest_lid_aside.xy)))
        
        if lid is None:
            return s.fail('perception')
        
        # Determine the box's orientation for alignment.
        box_yaw = 0.0
        if box.box:
            box_yaw = box.box.yaw
        elif box.axis is not None:
            box_yaw = math.atan2(box.axis[1], box.axis[0])
            
        # The lid must line up with the box's square rim. 
        # 'faces' alignment ensures the square sides are parallel to the box's yaw.
        dest_lid_back = place_on(box, lid, orient=('faces', box_yaw))
        
        # Pick the lid. We want to pick it by the knob if possible.
        # If it's 'block' kind, pick_for will pick sides (risky if > 80mm).
        # If it's 'lid' kind, it's picked by the knob.
        held_lid, why = pick_for(r, lid, dest_lid_back, close_s=0.3)
        if held_lid is None:
            return s.fail(why)
        
        # Use compliant descent and a slightly longer wait to ensure the lid's 
        # skirt slides into the box without moving the box itself.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None
