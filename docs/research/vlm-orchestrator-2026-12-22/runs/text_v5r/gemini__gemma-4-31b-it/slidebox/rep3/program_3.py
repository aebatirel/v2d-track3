from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Identify the lid, box, and pedestal.
    2. Slide the lid open by its knob.
    3. Pick the block from inside the box and place it on the pedestal.
    4. Slide the lid closed again.
    """

    # Constants from task description
    LID_OPEN_DIST = 0.085  # Lid slides out 7.8-8.6 cm
    
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        
        # Identify the pedestal among blocks.
        # Pedestal: 3.2-3.8 cm square.
        # Box: 10.5-11.5 cm long.
        # The block is hidden at the start.
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception')
        
        # The pedestal is the smaller of the visible blocks (box vs pedestal)
        pedestal = min(blocks, key=lambda b: b.length)
        
        if lid is None or pedestal is None:
            return s.fail('perception')
        
        # Store initial lid center to ensure it's closed properly later.
        lid_start_center = lid.center

    # The lid slides along its long axis. The knob is near the end that slides out.
    knob_pos = lid.knob['center']
    axis = lid.axis
    # Direction is along the axis, whichever way points towards the knob.
    direction = axis if np.dot(knob_pos - lid.center, axis) > 0 else -axis

    with step(r, 'open_lid') as s:
        # Grasp the knob.
        grasp_place = place_at(knob_pos, z=lid.knob['top'])
        held_lid, why = pick_for(r, lid, grasp_place)
        if held_lid is None:
            return s.fail(why)
        
        # Calculate target position for the reference point.
        # Reference point for lid is the middle of the plate's underside.
        current_pos = held_lid.where(r)
        target_xy = lid_start_center + direction * LID_OPEN_DIST
        
        # Move the lid out, lifting slightly (1cm) to reduce rail friction.
        # Using move_object to ensure it follows the path accurately.
        move_object(r, held_lid, place_at(target_xy, z=current_pos[2] + 0.01), T=2.0)
        
        let_go(r, held_lid)

    with step(r, 'get_block') as s:
        # Look again to see the block now revealed.
        sc = see(r)
        # The block is the 'block' that is not the pedestal and not the box.
        # Block: 1.9-2.2 cm. Pedestal: 3.2-3.8 cm. Box: 10.5-11.5 cm.
        target_block = None
        all_blocks = sc.all('block')
        for b in all_blocks:
            if b.id != pedestal.id and b.length < 0.05:
                target_block = b
                break
        
        if target_block is None:
            return s.fail('perception')
            
        # Place the block on the pedestal.
        dest = place_on(pedestal, target_block)
        held_block, why = pick_for(r, target_block, dest)
        if held_block is None:
            return s.fail(why)
            
        why_put = put(r, held_block, dest)
        if why_put:
            return s.fail(why_put)

    with step(r, 'close_lid') as s:
        # Look again to find the open lid's knob.
        sc = see(r)
        lid_open = sc.find('lid')
        if lid_open is None:
            return s.fail('perception')

        knob_open_pos = lid_open.knob['center']
        grasp_place_close = place_at(knob_open_pos, z=lid_open.knob['top'])
        
        held_lid_close, why = pick_for(r, lid_open, grasp_place_close)
        if held_lid_close is None:
            return s.fail(why)
            
        # Move the lid back to its original closed center.
        current_pos_close = held_lid_close.where(r)
        # Lift slightly to avoid dragging against the rails while closing.
        move_object(r, held_lid_close, place_at(lid_start_center, z=current_pos_close[2] + 0.01), T=2.0)
        
        let_go(r, held_lid_close)

    return None
