from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    1. Open the sliding lid by grasping the knob and pulling it.
    2. Extract the block that was hidden inside.
    3. Place the block on the pedestal.
    4. Close the sliding lid.
    """

    # --- Phase 1: Initial Perception ---
    with step(r, 'initial_look') as s:
        sc = see(r)
        # Identify the knob. The knob is always 'kind': 'knob'.
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # Identify the box and pedestal.
        # Box is the largest block; pedestal is the smaller one.
        blocks = sc.all(kind='block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        sorted_blocks = sorted(blocks, key=lambda b: b.length * b.width, reverse=True)
        box = sorted_blocks[0]
        pedestal = sorted_blocks[1]
        
        # Reference positions
        # The reference point for a knob is the middle of its underside.
        # We use the box's top as the base height for the knob's reference point.
        knob_z = box.top
        orig_knob_xy = np.array(knob.center)
        box_center = np.array(box.center)

    # Calculate sliding direction: from box center towards the knob.
    vec = orig_knob_xy - box_center
    dir_norm = vec / np.linalg.norm(vec)
    
    # --- Phase 2: Open the lid ---
    with step(r, 'open_lid') as s:
        # The lid slides out 7.8-8.6 cm. 
        # Pulling it by 6.5 cm should be enough to expose the block and avoid 
        # reaching beyond the arm's 25cm limit if the box is far (up to 18.5cm).
        open_dist = 0.065
        open_xy = orig_knob_xy + dir_norm * open_dist
        
        # Use a very low hover and a small lift to avoid dragging the box.
        open_place = place_at(open_xy, z=knob_z, hover=knob_z + 0.02)
        
        # Use a small lift to prevent tugging the box during the initial move.
        held, why = pick_for(r, knob, open_place, lift=0.005, at='mid')
        if held is None:
            return s.fail(why)
        
        why = put(r, held, open_place)
        if why:
            return s.fail(why)

    # --- Phase 3: Extract the block ---
    with step(r, 'get_block') as s:
        sc = see(r)
        # The block inside the box should now be visible.
        # It's the block that isn't the box or the pedestal.
        block = None
        for b in sc.all(kind='block'):
            if b.id != box.id and b.id != pedestal.id:
                block = b
                break
        
        if block is None:
            return s.fail('perception')
        
        # Target: place the block on the pedestal.
        # Align the block's faces with the pedestal's.
        dest = place_on(pedestal, block, orient=('faces', pedestal.box.yaw))
        
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # --- Phase 4: Close the lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the knob again in the current scene.
        knob_now = sc.find('knob')
        if knob_now is None:
            return s.fail('perception')
            
        # Slide the knob back to its original closed position.
        close_place = place_at(orig_knob_xy, z=knob_z, hover=knob_z + 0.02)
        
        held, why = pick_for(r, knob_now, close_place, lift=0.005, at='mid')
        if held is None:
            return s.fail(why)
        
        why = put(r, held, close_place)
        if why:
            return s.fail(why)

    return None
