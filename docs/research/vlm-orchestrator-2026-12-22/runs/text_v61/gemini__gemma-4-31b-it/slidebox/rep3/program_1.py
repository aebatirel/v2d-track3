from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    1. Open the sliding lid using its knob.
    2. Extract the block from the box.
    3. Place the block on the pedestal.
    4. Close the sliding lid.
    """
    
    with step(r, 'initial_look') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        lid = knob.on
        if lid is None:
            return s.fail('perception')
        
        # Find the box and pedestal. 
        # The box is the largest block (excluding the lid).
        # The pedestal is the second largest block (excluding the lid).
        all_blocks = sc.all('block')
        other_blocks = [b for b in all_blocks if b != lid]
        if len(other_blocks) < 2:
            return s.fail('perception')
        
        box = other_blocks[0]
        pedestal = other_blocks[1]
        
    # Calculate direction to slide the lid open.
    # The lid slides out over the end where the knob is located.
    dir_vec = np.array(knob.center) - np.array(lid.center)
    dir_norm = dir_vec / np.linalg.norm(dir_vec)
    
    # --- Phase 1: Open the lid ---
    with step(r, 'open_lid') as s:
        # The lid slides out about 8 cm. We target 9 cm to ensure it's fully open.
        open_xy = np.array(knob.center) + dir_norm * 0.09
        # z for the knob's reference point (underside) is the lid's top height.
        open_place = place_at(open_xy, z=knob.base)
        
        # We use pick_for and put as a way to slide the knob.
        held, why = pick_for(r, knob, open_place)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, open_place)
        if why:
            return s.fail(why)

    # --- Phase 2: Extract the block ---
    with step(r, 'get_block') as s:
        sc = see(r)
        # After opening the lid, the block should be visible.
        # It is the block that is not the box, lid, or pedestal.
        all_blocks = sc.all('block')
        inner_blocks = [b for b in all_blocks if b not in [box, lid, pedestal]]
        if not inner_blocks:
            return s.fail('perception')
        
        block = inner_blocks[0]
        
        # Target: place the block on the pedestal.
        dest = place_on(pedestal, block)
        
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # --- Phase 3: Close the lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # Slide the knob back. Target is the original position (or slightly beyond to ensure closure).
        # We can use the direction vector calculated earlier.
        closed_xy = np.array(knob.center) - dir_norm * 0.1
        closed_place = place_at(closed_xy, z=knob.base)
        
        held, why = pick_for(r, knob, closed_place)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, closed_place)
        if why:
            return s.fail(why)

    return None

