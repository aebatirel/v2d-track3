from lib4 import *

def run(r, sk, **options):
    """
    Task: Put a toy block inside a toy box and replace the lid.
    1. Remove the lid by the knob and place it aside.
    2. Place the toy block into the box.
    3. Replace the lid, ensuring it is aligned with the box to avoid dragging.
    """
    
    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Place the lid aside so it's out of the way.
        # Dist 15cm is usually safe in the workspace.
        dest_lid_aside = place_aside(r, lid, dist=0.15)
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        held_lid, why = pick_for(r, lid, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Put the Toy Block in the Box ---
    with step(r, 'put_block') as s:
        sc = see(r)
        # The box and toy block will both likely be seen as 'block' since the box 
        # is square and likely too small or tall to be a 'tray'.
        blocks = sc.all('block')
        if len(blocks) < 2:
            # Fallback: find all parts that aren't the lid.
            others = [p for p in sc.all() if p.kind != 'lid']
            if len(others) < 2:
                return s.fail('perception')
            blocks = others
        
        # The box is significantly larger than the toy block.
        # Sort blocks by radius (half-width) to identify box vs block.
        blocks.sort(key=lambda b: b.radius, reverse=True)
        box = blocks[0]
        toy_block = blocks[1]
        
        # The box floor is 4mm thick. The reference point of the toy block 
        # (its underside) should be at z=0.004.
        # We set a hover height above the box's rim (box.top).
        # We add the box itself as an obstacle to avoid collisions during the carry.
        dest_toy = place_at(
            box.center, 
            z=0.004, 
            hover=box.top + 0.02, 
            clear=[(box.center, box.radius, box.top)]
        )
        
        held_toy, why = pick_for(r, toy_block, dest_toy)
        if held_toy is None:
            return s.fail(why)
        
        why = put(r, held_toy, dest_toy)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        lid_aside = sc.find('lid')
        if lid_aside is None:
            return s.fail('perception')
        
        # We need the box again to get its current position and axis for alignment.
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception')
        box = max(blocks, key=lambda b: b.radius)
        
        # The lid has a skirt 7mm deep. place_on's 'depth' parameter 
        # describes how much the held part extends below its reference point.
        # For the lid, the reference point is the plate's underside.
        # orient=('axis', box.axis) aligns the square lid's axis with the box's axis.
        dest_lid_back = place_on(
            box, 
            lid_aside, 
            depth=0.007, 
            orient=('axis', box.axis)
        )
        
        held_lid, why = pick_for(r, lid_aside, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
        
        # Use compliant=True to allow the skirt to slide into the box opening
        # without pushing the box across the table if there's a slight misalignment.
        why = put(r, held_lid, dest_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None

