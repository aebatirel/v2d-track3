from lib4 import *

def run(r, sk, **options):
    """
    Task: Put a toy block in a toy box and put the lid back on.
    
    Process:
    1. Remove the lid from the box and place it aside.
    2. Place the toy block into the box.
    3. Replace the lid on the box, ensuring it is aligned and level.
    """

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Save lid center to identify the box later if needed
        box_center_guess = lid.center
        
        # Try finding a place to put the lid aside. 
        # The box is at 16-20cm, robot reach is ~25cm. 
        # Small distances are safer to stay within reach.
        place_lid_aside = None
        for d in [0.06, 0.04, 0.08]:
            place_lid_aside = place_aside(r, lid, dist=d, scene=sc, clear_r=0.03)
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

    # --- Phase 2: Put Toy Block in Box ---
    with step(r, 'put_block_in_box') as s:
        sc = see(r)
        
        # The box is now visible. It might be a 'tray' or a 'block'.
        box = sc.find('tray')
        if box is None:
            blocks = sc.all('block')
            if blocks:
                # The box is the largest object remaining near the center guess.
                # We filter by distance to the original box position to avoid the toy block.
                candidates = [b for b in blocks if numpy.linalg.norm(numpy.array(b.center) - numpy.array(box_center_guess)) < 0.1]
                if candidates:
                    box = max(candidates, key=lambda b: b.radius if b.radius else 0)
                else:
                    # Fallback to largest block if no candidates near guess
                    box = max(blocks, key=lambda b: b.radius if b.radius else 0)
        
        if box is None:
            return s.fail('perception')
        
        # Identify the toy block (the smallest block that is NOT the box).
        blocks = sc.all('block')
        toy_block = None
        if blocks:
            # Use identity check 'is not' to avoid numpy array comparison errors.
            candidates = [b for b in blocks if b is not box]
            if candidates:
                toy_block = min(candidates, key=lambda b: b.radius if b.radius else 0)
            elif len(blocks) == 1 and box.kind == 'tray':
                # If the box was seen as a tray, the only block is the toy.
                toy_block = blocks[0]
        
        if toy_block is None:
            return s.fail('perception')
        
        # Plan placement: place_in works for trays/cups.
        # Box floor is 4mm thick.
        if box.kind == 'tray':
            dest_block = place_in(box, toy_block, floor=0.004, descent_speed=0.01)
        else:
            # If seen as a block, we use place_at the center.
            dest_block = place_at(box.center, z=0.004, descent_speed=0.01)
        
        held_block, why = pick_for(r, toy_block, dest_block)
        if held_block is None:
            return s.fail(why)
            
        # compliant=True prevents dragging the box if the descent is slightly off.
        why = put(r, held_block, dest_block, compliant=True)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        
        # Find the lid and the box again.
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The box should be where it was.
        box = sc.find('tray')
        if box is None:
            blocks = sc.all('block')
            if blocks:
                # Box is the largest block that isn't the lid.
                candidates = [b for b in blocks if b is not lid]
                if candidates:
                    box = max(candidates, key=lambda b: b.radius if b.radius else 0)
        
        if box is None:
            return s.fail('perception')
        
        # Lid replacement:
        # - depth=0.007 for the 7mm skirt.
        # - gap=0.0 means the plate underside sits on the rim.
        # - orient=('axis', box.az) aligns the square lid with the square box.
        # - Very low descent speed and compliance to ensure the skirt slides in.
        place_lid_on = place_on(
            box, 
            lid, 
            depth=0.007, 
            gap=0.0, 
            orient=('axis', box.az), 
            descent_speed=0.005
        )
        
        held_lid, why = pick_for(r, lid, place_lid_on)
        if held_lid is None:
            return s.fail(why)
            
        # Use wait=0.5 and compliant=True for a secure, non-dragging fit.
        why = put(r, held_lid, place_lid_on, wait=0.5, compliant=True)
        if why:
            return s.fail(why)

    return None
