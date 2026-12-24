from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside safely.
    2. Put the toy block into the box.
    3. Replace the lid, ensuring it's aligned and doesn't move the box.
    """

    # --- Phase 1: Remove Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        # The lid is typically a 'lid' kind, or a 'block' on top of another 'block'
        lid = sc.find('lid')
        if lid is None:
            # Look for a block that is standing on something (the box)
            on_something = [b for b in sc.all('block') if b.on is not None]
            if on_something:
                lid = on_something[0]
            else:
                # Fallback: find the largest block (lid is ~8.6cm, toy is ~2.5cm)
                blocks = sc.all('block')
                if blocks:
                    lid = max(blocks, key=lambda b: b.length)
                else:
                    return s.fail('perception')

        if lid is None:
            return s.fail('perception')

        # Try a few different distances to find a reachable spot.
        # The box is 16-20cm from base. 12-25cm is reachable.
        # distances: 5cm, 8cm, 12cm
        place_lid_aside = None
        for d in [0.05, 0.08, 0.12, 0.03]:
            place_lid_aside = place_aside(r, lid, dist=d, scene=sc, clear_r=0.03)
            if place_lid_aside is not None:
                break
        
        if place_lid_aside is None:
            return s.fail('unreachable')
            
        # Pick the lid by the knob.
        held_lid, why = pick_for(r, lid, place_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place Block in Box ---
    with step(r, 'block_in_box') as s:
        sc = see(r)
        
        # Identify the box: the largest container/block remaining.
        box = sc.find('tray')
        if box is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            # Box is the largest block (~8cm).
            blocks.sort(key=lambda b: b.length, reverse=True)
            box = blocks[0]
            
        # Identify the toy block: the smallest block (~2.5cm).
        all_blocks = sc.all('block')
        toy_block = None
        # Exclude the box from toy candidates.
        candidates = [b for b in all_blocks if b.id != box.id]
        if not candidates:
            return s.fail('perception')
        # The toy block is the smallest one.
        candidates.sort(key=lambda b: b.length)
        toy_block = candidates[0]
        
        if toy_block is None or box is None:
            return s.fail('perception')

        # To avoid pushing the box, use a precise insertion.
        if box.kind == 'tray':
            # Box is a tray, use the built-in helper.
            dest_block = place_in(box, toy_block, floor=0.004)
        elif box.kind == 'block':
            # Box is a block, check for a hole (opening) to avoid pushing the rim.
            holes = openings(box)
            if holes:
                # The toy block fits in the box opening.
                dest_block = place_in_opening(box, holes[0], toy_block, depth=0.02)
            else:
                # Fallback if no hole is seen: a simple place_at with clearance.
                dest_block = place_at(
                    box.center, 
                    z=0.004, 
                    clear=[(box.center, box.radius, box.top)]
                )
        else:
            return s.fail('perception')
        
        held_block, why = pick_for(r, toy_block, dest_block)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        
        # Find the box and lid again.
        box = sc.find('tray')
        if box is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            blocks.sort(key=lambda b: b.length, reverse=True)
            box = blocks[0]
            
        lid = sc.find('lid')
        if lid is None:
            blocks = sc.all('block')
            # Lid is larger than the toy block.
            lid_cands = [b for b in blocks if b.id != box.id and b.length > 0.05]
            if not lid_cands:
                return s.fail('perception')
            lid = lid_cands[0]
            
        if lid is None or box is None:
            return s.fail('perception')
        
        # Alignment is crucial to avoid pushing the box and to make the lid sit level.
        orient_goal = None
        if box.kind == 'block' and box.box is not None:
            orient_goal = ('faces', box.box.yaw)
        elif box.kind == 'tray':
            # Use the tray's axis to determine yaw (atan2 of the axis vector).
            yaw = np.arctan2(box.axis[1], box.axis[0])
            orient_goal = ('faces', yaw)
        
        # The lid has a skirt 7mm deep.
        place_lid_back = place_on(
            box, 
            lid, 
            depth=0.007, 
            orient=orient_goal
        )
        
        held_lid, why = pick_for(r, lid, place_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # compliant=True allows the lid to glide into the box opening.
        why = put(r, held_lid, place_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None

