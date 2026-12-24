from lib4 import *

def run(r, sk, **options):
    """
    Task: Put a toy block inside a toy box and replace the lid.
    1. Remove the lid by its knob and place it aside, ensuring it doesn't cover the toy block.
    2. Identify the toy block and the box, and place the block inside the box.
    3. Align the lid with the box and place it back on top.
    """
    
    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            # Fallback: the lid is typically the largest object at the start
            parts = sc.all()
            if not parts:
                return s.fail('perception')
            lid = max(parts, key=lambda p: p.radius)
            if lid.kind != 'lid':
                # If the largest isn't a lid, we might be in trouble, but we'll try
                s.note(f"Lid not found by kind, using largest part: {lid.kind}")

        # Use the current scene to avoid placing the lid on top of the toy block.
        # dist=0.15 is usually safe; clear_r=0.05 ensures a gap around other parts.
        dest_lid_aside = place_aside(r, lid, dist=0.15, scene=sc, clear_r=0.05)
        if dest_lid_aside is None:
            # Try a different distance if 0.15 fails
            dest_lid_aside = place_aside(r, lid, dist=0.12, scene=sc, clear_r=0.05)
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
        parts = sc.all()
        if len(parts) < 2:
            return s.fail('perception')
        
        # Robust Identification:
        # The box is the largest remaining object (or second largest if lid is still large).
        # The toy block is the smallest object on the table.
        # Sizes: Box ~8cm, Lid ~8.8cm, Toy Block ~2.5cm.
        
        # To be safe, sort all seen parts by radius.
        sorted_parts = sorted(parts, key=lambda p: p.radius, reverse=True)
        
        # The box should be one of the largest.
        # The toy block should be the smallest.
        box = sorted_parts[0] 
        toy_block = sorted_parts[-1]
        
        # The block's reference point (underside) goes to the box floor.
        # Box walls are 4mm thick.
        dest_toy = place_at(
            box.center, 
            z=0.004, 
            hover=box.top + 0.03, 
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
        parts = sc.all()
        if len(parts) < 2:
            return s.fail('perception')
        
        # Again, identify box and lid.
        sorted_parts = sorted(parts, key=lambda p: p.radius, reverse=True)
        box = sorted_parts[0]
        # The lid is the other large object.
        # If there are 3 parts (box, lid, toy_block_in_box), it's index 1.
        # If there are 2 (box, lid), it's index 1.
        lid_aside = sorted_parts[1]
        
        # The lid's plate is a few mm above the rim.
        # The skirt is 7mm deep and leans inward.
        # We align the lid's axis with the box's axis for the skirt to fit.
        # 'depth=0.007' tells the library how far the skirt extends below the plate.
        dest_lid_back = place_on(
            box, 
            lid_aside, 
            depth=0.007, 
            orient=('axis', box.axis)
        )
        
        held_lid, why = pick_for(r, lid_aside, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
        
        # Use compliant=True so the skirt slides into the opening without dragging the box.
        why = put(r, held_lid, dest_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None
