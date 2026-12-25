from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Identify the lid and the pedestal.
    2. Determine the sliding direction from the lid's geometry.
    3. Open the lid by picking the knob and sliding it linearly.
    4. Pick the revealed block and place it on the pedestal.
    5. Close the lid by sliding it back to the starting position.
    """

    # Constants
    LID_OPEN_DIST = 0.085  # Approximate slide distance for a fully open lid

    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        pedestal = sc.find('block')
        
        if lid is None or pedestal is None:
            return s.fail('perception')
        
        # The lid.center is the knob's center.
        # The reference point (RP) for a lid is the center of the plate's underside.
        # We estimate the plate's center from the overall distribution of points.
        plate_center = np.mean(lid.P[:, :2], axis=0)
        
        # The sliding direction is from the plate's center towards the knob.
        slide_dir = np.array(lid.center) - plate_center
        dist_knob_to_plate = np.linalg.norm(slide_dir)
        if dist_knob_to_plate < 1e-3:
            # Fallback to axis if points are too centered
            slide_dir = lid.axis
        else:
            slide_dir /= dist_knob_to_plate
            
        # Store starting reference point and the lid's top for the Places
        rp_start = plate_center
        lid_top = lid.top

    with step(r, 'open_lid') as s:
        # The target reference point when open
        rp_open = rp_start + slide_dir * LID_OPEN_DIST
        
        # We use place_at to define the goal for pick_for. 
        # This ensures the grasp chosen is reachable for both the start and the open position.
        # We set a lower hover to avoid unnecessary height and potential reachability issues.
        open_place = place_at(rp_open, z=lid_top, hover=lid_top + 0.02)
        
        # pick_for will handle the knob grasp and a small lift.
        held_lid, why = pick_for(r, lid, open_place)
        if held_lid is None:
            return s.fail(why)
        
        # Use move_object for a linear translation along the rails.
        # The robot must move the reference point to rp_open.
        move_object(r, held_lid, open_place, T=2.0)
        
        # Release the lid.
        let_go(r, held_lid)

    with step(r, 'get_block') as s:
        # Look again to find the block now revealed inside the box.
        sc = see(r)
        all_blocks = sc.all('block')
        
        # The target block is the one that is NOT the pedestal.
        target_block = None
        for b in all_blocks:
            if b.id != pedestal.id:
                target_block = b
                break
        
        if target_block is None:
            return s.fail('perception')
            
        # Goal: block upright on the pedestal.
        # place_on centres the part on the pedestal's top.
        dest_block = place_on(pedestal, target_block)
        
        # pick_for will plan a grasp suitable for placing on the pedestal.
        held_block, why = pick_for(r, target_block, dest_block)
        if held_block is None:
            return s.fail(why)
            
        # put executes the move and the release.
        why_put = put(r, held_block, dest_block)
        if why_put:
            return s.fail(why_put)

    with step(r, 'close_lid') as s:
        # Look again to find the open lid.
        sc = see(r)
        lid_open = sc.find('lid')
        if lid_open is None:
            return s.fail('perception')

        # Goal: return reference point to rp_start.
        closed_place = place_at(rp_start, z=lid_top, hover=lid_top + 0.02)
        
        # Grasp the knob again.
        held_lid_close, why = pick_for(r, lid_open, closed_place)
        if held_lid_close is None:
            return s.fail(why)
            
        # Slide it back.
        move_object(r, held_lid_close, closed_place, T=2.0)
        
        # Release the lid.
        let_go(r, held_lid_close)

    return None

