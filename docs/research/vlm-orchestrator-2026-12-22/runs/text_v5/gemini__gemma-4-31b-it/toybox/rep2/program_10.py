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
        # The lid is typically a 'lid' kind.
        lid = sc.find('lid')
        if lid is None:
            # Fallback: find the largest block that might be the lid (lid ~8.6cm, toy ~2.5cm)
            blocks = sc.all('block')
            if blocks:
                lid = max(blocks, key=lambda b: b.length)
            else:
                return s.fail('perception')

        # Try multiple distances to find a reachable spot for the lid.
        # The box is 16-20cm from base. Reachable is roughly 12-25cm.
        # We try several distances, prioritizing smaller ones and towards the base.
        place_lid_aside = None
        for d in [0.05, 0.1, 0.08, 0.12, 0.04, 0.06]:
            place_lid_aside = place_aside(r, lid, dist=d, scene=sc, clear_r=0.02)
            if place_lid_aside is not None:
                break
        
        if place_lid_aside is None:
            return s.fail('unreachable')
            
        # Pick the lid by its knob (pick_for uses the knob for lid kind automatically).
        held_lid, why = pick_for(r, lid, place_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place Block in Box ---
    with step(r, 'block_in_box') as s:
        sc = see(r)
        
        # Identify the box: the largest remaining object that isn't the lid.
        # The box is roughly 8cm.
        box = sc.find('tray')
        if box is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            # The box is larger than the toy block.
            blocks.sort(key=lambda b: b.length, reverse=True)
            box = blocks[0]
            
        # Identify the toy block: the smallest block.
        all_blocks = sc.all('block')
        toy_block = None
        candidates = [b for b in all_blocks if b.id != box.id]
        if not candidates:
            return s.fail('perception')
        candidates.sort(key=lambda b: b.length)
        toy_block = candidates[0]
        
        if toy_block is None or box is None:
            return s.fail('perception')

        # Determine the destination. We avoid 'place_in_opening' because 'fits' 
        # can be overly strict with square-in-round perception errors.
        if box.kind == 'tray':
            # use floor=0.004 as given in task description (walls/floor 4mm thick)
            dest_block = place_in(box, toy_block, floor=0.004)
        else:
            # Treat as a block. We use place_at with a high hover to clear the walls.
            # Reference point is the underside of the block.
            # Height z=0.004 (floor of box).
            # Hover: box.top + 5cm to ensure we are well above the rim before descending.
            dest_block = place_at(
                box.center, 
                z=0.004, 
                hover=box.top + 0.05,
                clear=[(box.center, box.radius, box.top)]
            )
        
        held_block, why = pick_for(r, toy_block, dest_block)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        
        # Find box and lid again.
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
            # The lid is larger than the toy block.
            lid_cands = [b for b in blocks if b.id != box.id and b.length > 0.05]
            if not lid_cands:
                return s.fail('perception')
            lid = lid_cands[0]
            
        if lid is None or box is None:
            return s.fail('perception')
        
        # Alignment is critical to avoid pushing the box and to make the lid sit level.
        orient_goal = None
        if box.kind == 'block' and box.box is not None:
            orient_goal = ('faces', box.box.yaw)
        elif box.kind == 'tray':
            # Use the tray's axis to determine the yaw.
            yaw = np.arctan2(box.axis[1], box.axis[0])
            orient_goal = ('faces', yaw)
        
        # The lid has a skirt 7mm deep. We use depth=0.007.
        place_lid_back = place_on(
            box, 
            lid, 
            depth=0.007, 
            orient=orient_goal
        )
        
        held_lid, why = pick_for(r, lid, place_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # Use compliant=True to allow the skirt to slide into the box opening.
        why = put(r, held_lid, place_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None

