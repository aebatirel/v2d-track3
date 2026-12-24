from lib5 import *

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
        lid = sc.find('lid')
        if lid is None:
            # Fallback: find the largest block sitting on something (the box)
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            blocks.sort(key=lambda b: b.length, reverse=True)
            lid = blocks[0]
        
        if lid is None:
            return s.fail('perception')

        # Find a reachable spot to place the lid.
        # The box is 16-20cm from base. Workspace is 12-25cm.
        # Use a small distance to stay within reach.
        place_lid_aside = None
        # Try distance from center. 0.05 - 0.10 is usually a safe range.
        for d in [0.07, 0.05, 0.10, 0.03]:
            place_lid_aside = place_aside(r, lid, dist=d, scene=sc, clear_r=0.05)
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
        
        # Identify the box: the large container remaining.
        box = sc.find('tray')
        if box is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            # Box is the largest remaining block (~8cm).
            blocks.sort(key=lambda b: b.length, reverse=True)
            box = blocks[0]
            
        # Identify the toy block: the smallest block (~2.5cm).
        blocks = sc.all('block')
        toy_block = None
        # Exclude the box from toy candidates.
        candidates = [b for b in blocks if b.id != box.id]
        if not candidates:
            return s.fail('perception')
        # The toy block is the smallest one.
        candidates.sort(key=lambda b: b.length)
        toy_block = candidates[0]
        
        if toy_block is None or box is None:
            return s.fail('perception')

        # Target for the toy block.
        # Box floor is 4mm thick. Use place_in if it's a tray.
        if box.kind == 'tray':
            dest_block = place_in(box, toy_block, floor=0.004)
        else:
            # Use place_at with a clear path over the rim.
            # Box rim is at box.top.
            dest_block = place_at(
                box.center, 
                z=0.004, 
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
            # Lid is ~8.6cm, Box is ~8.2cm, Toy is ~2.5cm.
            lid_cands = [b for b in blocks if b.id != box.id and b.length > 0.06]
            if not lid_cands:
                return s.fail('perception')
            lid = lid_cands[0]
            
        if lid is None or box is None:
            return s.fail('perception')
        
        # Lid orientation: The prompt says it fits in any of its 4 quarter turns.
        # If the lid has a box record, align with the box faces. Otherwise, use None.
        orient_goal = None
        if lid.box is not None and box.box is not None:
            orient_goal = ('faces', box.box.yaw)
        
        # Lid plate underside is at the rim. The skirt is 7mm deep.
        # Depth=0.007 means the lowest point (bottom of skirt) is at box.top - 0.007.
        place_lid_back = place_on(
            box, 
            lid, 
            depth=0.007, 
            orient=orient_goal
        )
        
        held_lid, why = pick_for(r, lid, place_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # Use compliant=True to allow the lid to center itself using the lead-in
        # without dragging the box.
        why = put(r, held_lid, place_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None
