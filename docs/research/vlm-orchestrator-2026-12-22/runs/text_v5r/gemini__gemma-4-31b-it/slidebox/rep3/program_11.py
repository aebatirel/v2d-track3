from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Identify the lid and the pedestal.
    2. Calculate the sliding direction based on the knob's position relative to the lid's center.
    3. Open the lid by picking the knob and sliding it to the open position.
    4. Pick the revealed block and place it on the pedestal.
    5. Close the lid by sliding it back to the closed position.
    """

    # Constants from task description
    LID_THICKNESS = 0.004
    LID_OPEN_DIST = 0.085 # Max slide is 8.6 cm
    
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        pedestal = sc.find('block') # Initially, only the pedestal is visible as a block
        
        if lid is None or pedestal is None:
            return s.fail('perception')
        
        # The lid's reference point (RP) for calculations is the middle of the plate's underside.
        # We estimate this from the centroid of the lid's points.
        start_rp = np.mean(lid.P[:, :2], axis=0)
        
        # The knob is at lid.center. The sliding direction is from the plate center to the knob.
        # The lid slides out over the end that the knob is near.
        slide_vec = lid.center - start_rp
        slide_dist = np.linalg.norm(slide_vec)
        if slide_dist < 1e-3:
            # Fallback to the lid's axis if centroid is too close to knob
            slide_dir = lid.axis
        else:
            slide_dir = slide_vec / slide_dist
            
        # The target reference point when the lid is fully open
        end_rp = start_rp + slide_dir * LID_OPEN_DIST

    with step(r, 'open_lid') as s:
        # Use a low hover height to ensure reachability for the SO-101 arm.
        # High hover heights often lead to wrist joint limit issues (unreachable).
        place_open = place_at(end_rp, z=LID_THICKNESS, hover=0.04)
        
        held_lid, why = pick_for(r, lid, place_open)
        if held_lid is None:
            return s.fail(why)
        
        # move_object moves the held part's reference point to the target xyz.
        # We slide the lid along its rails to the open position.
        move_object(r, held_lid, np.r_[end_rp, LID_THICKNESS], T=2.0)
        
        let_go(r, held_lid)

    with step(r, 'get_block') as s:
        sc = see(r)
        # Now that the lid is open, we should see the target block.
        # The target block is the one that is NOT the pedestal.
        target_block = sc.find('block', exclude=[pedestal])
        
        if target_block is None:
            return s.fail('perception')
            
        # Place the block centered on top of the pedestal.
        dest_block = place_on(pedestal, target_block)
        
        held_block, why = pick_for(r, target_block, dest_block)
        if held_block is None:
            return s.fail(why)
            
        why_put = put(r, held_block, dest_block)
        if why_put:
            return s.fail(why_put)

    with step(r, 'close_lid') as s:
        sc = see(r)
        lid_open = sc.find('lid')
        if lid_open is None:
            return s.fail('perception')

        # Define the goal as the original starting reference point.
        # Again, use a low hover for reachability.
        place_closed = place_at(start_rp, z=LID_THICKNESS, hover=0.04)
        
        held_lid_close, why = pick_for(r, lid_open, place_closed)
        if held_lid_close is None:
            return s.fail(why)
            
        # Slide the reference point back to the start position to close the box.
        move_object(r, held_lid_close, np.r_[start_rp, LID_THICKNESS], T=2.0)
        
        let_go(r, held_lid_close)

    return None
