from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Identify the lid, box, and pedestal.
    2. Slide the lid open by its knob using a low-lift grasp to avoid dragging the box.
    3. Pick the block from inside the box and place it on the pedestal.
    4. Slide the lid closed again.
    """

    # Constants from task description
    LID_OPEN_DIST = 0.082  # Lid slides out 7.8-8.6 cm
    LID_THICKNESS = 0.004   # 4 mm
    
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        blocks = sc.all('block')
        
        if lid is None or not blocks:
            return s.fail('perception')
        
        # Pedestal: 3.2-3.8 cm square. Box: 10.5-11.5 cm long.
        # The pedestal is the smaller block among the initial visible ones.
        pedestal = min(blocks, key=lambda b: b.length)
        
        # Store initial lid state for closing.
        lid_start_center = lid.center
        lid_z = lid.knob['base_top'] - LID_THICKNESS if 'base_top' in lid.knob else lid.top - 0.02  # Approximation for underside
        # A more reliable z for the lid's reference point (middle of plate's underside):
        # Based on API: lid.knob['base_top'] is the plate's top.
        ref_z = lid.knob['base_top'] - LID_THICKNESS

    # The lid slides out over the end near the knob.
    # Slide direction is from the lid center towards the knob.
    knob_pos = lid.knob['center']
    vec = knob_pos - lid_start_center
    slide_direction = vec / np.linalg.norm(vec)

    with step(r, 'open_lid') as s:
        # The target place is where the lid's reference point (center of underside) goes.
        open_xy = lid_start_center + slide_direction * LID_OPEN_DIST
        open_place = place_at(open_xy, z=ref_z)
        
        # We must use a very small lift to avoid dragging the box or jamming.
        # pick_for on a 'lid' kind grasps the knob automatically.
        held_lid, why = pick_for(r, lid, open_place, lift=0.005)
        if held_lid is None:
            return s.fail(why)
        
        # Move the lid along the rail.
        move_object(r, held_lid, open_place, T=2.0)
        
        # Let go and fold away.
        let_go(r, held_lid)

    with step(r, 'get_block') as s:
        # Look again to see the revealed block.
        sc = see(r)
        target_block = None
        all_blocks = sc.all('block')
        for b in all_blocks:
            # The target block is the small one (1.9-2.2 cm), distinct from the pedestal.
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

        # Target is back to the original closed center.
        closed_place = place_at(lid_start_center, z=ref_z)
        
        # Grasp the lid again.
        held_lid_close, why = pick_for(r, lid_open, closed_place, lift=0.005)
        if held_lid_close is None:
            return s.fail(why)
            
        # Slide it back to close.
        move_object(r, held_lid_close, closed_place, T=2.0)
        
        let_go(r, held_lid_close)

    return None

