from lib4 import *
import numpy
import math

def run(r, sk, **options):
    """
    Task: Put a toy block in a toy box and put the lid back on.
    
    Process:
    1. Remove the lid from the box and place it aside.
    2. Identify the toy block and the box.
    3. Place the toy block into the box.
    4. Replace the lid on the box, ensuring it is aligned and level.
    """

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        r.home()
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Try a wider range of distances for place_aside to avoid 'unreachable'
        place_lid_aside = None
        for d in [0.1, 0.12, 0.08, 0.06, 0.05, 0.04]:
            place_lid_aside = place_aside(r, lid, dist=d, scene=sc, clear_r=0.03)
            if place_lid_aside is not None:
                break
                
        if place_lid_aside is None:
            return s.fail('unreachable')
            
        # Pick the lid by its knob
        held_lid, why = pick_for(r, lid, place_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Put Toy Block in Box ---
    with step(r, 'put_block_in_box') as s:
        r.home()
        sc = see(r)
        
        # Robustly identify the box and the toy block.
        # Box: identified as 'tray' or the largest 'block'.
        # Toy block: the smallest 'block' on the table.
        all_blocks = sc.all('block')
        tray = sc.find('tray')
        
        if tray:
            box = tray
            toy_block = None
            for b in all_blocks:
                if b is not tray:
                    toy_block = b
                    break
            if toy_block is None and all_blocks:
                toy_block = all_blocks[0]
        else:
            if len(all_blocks) < 2:
                return s.fail('perception')
            # Sort blocks by radius to distinguish box from toy block
            sorted_blocks = sorted(all_blocks, key=lambda b: b.radius if b.radius else 0, reverse=True)
            box = sorted_blocks[0]
            toy_block = sorted_blocks[-1]
            
        if box is None or toy_block is None:
            return s.fail('perception')
        
        # Define the target inside the box.
        if box.kind == 'tray':
            # floor=0.004 as specified in task (walls/floor 4mm).
            dest_block = place_in(box, toy_block, floor=0.004, descent_speed=0.01)
        else:
            # If seen as a block, the center is the centroid.
            # Use a high hover (0.07m) to clear the walls (4.8cm).
            dest_block = place_at(box.center, z=0.004, hover=0.07, descent_speed=0.01)
        
        held_block, why = pick_for(r, toy_block, dest_block)
        if held_block is None:
            return s.fail(why)
            
        # Use compliant=True to prevent dragging the box if the block hits the rim.
        why = put(r, held_block, dest_block, compliant=True)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        r.home()
        sc = see(r)
        
        # The lid should be identified as 'lid'. If not, fallback to 'block' search.
        lid = sc.find('lid')
        if lid is None:
            # Fallback: search for a flat-ish block that could be the lid
            for p in sc.all('block'):
                if p.radius > 0.04 and p.top < 0.07:
                    lid = p
                    break
        
        if lid is None:
            return s.fail('perception')
        
        # Re-identify the box.
        all_blocks = sc.all('block')
        tray = sc.find('tray')
        if tray:
            box = tray
        else:
            if not all_blocks:
                return s.fail('perception')
            box = max(all_blocks, key=lambda b: b.radius if b.radius else 0)
        
        if box is None:
            return s.fail('perception')
        
        # Lid replacement: 
        # - depth=0.007: the skirt is 7mm deep.
        # - gap=0.0: lid plate underside rests on the box rim.
        # - orient=('axis', box.az): align square lid with box axes.
        # - Low descent_speed and compliant=True ensure the skirt slides in.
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
            
        # Use compliance and a wait to ensure the lid is fully seated.
        why = put(r, held_lid, place_lid_on, wait=0.5, compliant=True)
        if why:
            return s.fail(why)

    return None

