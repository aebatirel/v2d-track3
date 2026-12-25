from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Identify the lid and the pedestal.
    2. Determine the sliding direction (from plate center to knob center).
    3. Open the lid by picking the knob and moving the lid linearly.
    4. Pick the revealed block and place it on the pedestal.
    5. Close the lid by moving it back to its original position.
    """

    # Constants
    LID_OPEN_DIST = 0.085  # Lid slides out approx 8cm
    LID_THICKNESS = 0.004

    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        pedestal = sc.find('block')
        
        if lid is None or pedestal is None:
            return s.fail('perception')
        
        # The lid.center is the knob's center.
        # To find the sliding direction, we calculate the center of the lid's points (mostly the plate).
        plate_center = np.mean(lid.P[:, :2], axis=0)
        slide_dir = np.array(lid.center) - plate_center
        dist = np.linalg.norm(slide_dir)
        if dist < 1e-3:
            # Fallback if points are too centered
            slide_dir = lid.axis
        else:
            slide_dir /= dist
        
        # Store the initial position of the knob to close it accurately.
        lid_start_center = np.array(lid.center)

    with step(r, 'open_lid') as s:
        # We use a simple place_at the knob's location for pick_for.
        # Since it's a 'lid', pick_for will target the knob.
        pick_place = place_at(lid.center, z=lid.top)
        held_lid, why = pick_for(r, lid, pick_place)
        if held_lid is None:
            return s.fail(why)
        
        # Target position for the knob when open.
        open_xy = lid_start_center + slide_dir * LID_OPEN_DIST
        open_dest = place_at(open_xy, z=lid.top)
        
        # move_object handles the linear translation of the held part.
        move_object(r, held_lid, open_dest, T=2.0)
        let_go(r, held_lid)

    with step(r, 'get_block') as s:
        # Look again to find the revealed block.
        sc = see(r)
        # The target block is the one that is NOT the pedestal.
        all_blocks = sc.all('block')
        target_block = None
        for b in all_blocks:
            if b.id != pedestal.id:
                target_block = b
                break
        
        if target_block is None:
            return s.fail('perception')
            
        # Place the block upright on the pedestal.
        # place_on uses the pedestal's center and top.
        dest = place_on(pedestal, target_block)
        
        # pick_for will choose a grasp that allows placement on the pedestal.
        held_block, why = pick_for(r, target_block, dest)
        if held_block is None:
            return s.fail(why)
            
        why_put = put(r, held_block, dest)
        if why_put:
            return s.fail(why_put)

    with step(r, 'close_lid') as s:
        # Look again to find the open lid.
        sc = see(r)
        lid_open = sc.find('lid')
        if lid_open is None:
            return s.fail('perception')

        # Grab the knob again.
        pick_place_close = place_at(lid_open.center, z=lid_open.top)
        held_lid_close, why = pick_for(r, lid_open, pick_place_close)
        if held_lid_close is None:
            return s.fail(why)
            
        # Target position is the original starting center.
        close_dest = place_at(lid_start_center, z=lid_open.top)
        
        move_object(r, held_lid_close, close_dest, T=2.0)
        let_go(r, held_lid_close)

    return None
