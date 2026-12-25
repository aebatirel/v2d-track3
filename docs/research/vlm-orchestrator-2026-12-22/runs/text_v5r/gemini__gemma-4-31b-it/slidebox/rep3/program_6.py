from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Identify the lid and the pedestal (the only block seen at the start).
    2. Calculate the sliding direction based on the lid's geometry (plate center to knob center).
    3. Slide the lid open using a linear move to avoid dragging the box.
    4. Find the block inside the box, pick it, and place it on the pedestal.
    5. Slide the lid closed by moving it back to its original position.
    """

    # Constants
    LID_OPEN_DIST = 0.082  # Average distance the lid slides out
    LID_THICKNESS = 0.004   # 4 mm

    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        # At the start, the block inside is hidden. The only 'block' should be the pedestal.
        pedestal = sc.find('block')
        
        if lid is None or pedestal is None:
            return s.fail('perception')
        
        # The lid's center is the knob center.
        # To find the slide direction, we find the center of the lid's plate.
        plate_pts = lid.P[:, :2]
        plate_center = np.mean(plate_pts, axis=0)
        
        # The lid slides out over the end the knob is near.
        # Vector from plate center to knob center points in the opening direction.
        slide_dir = np.array(lid.center) - plate_center
        slide_dir /= np.linalg.norm(slide_dir)
        
        # Store original knob position to slide it back later.
        lid_start_center = np.array(lid.center)
        
        # Reference z for the lid (underside height).
        # lid.knob['base_top'] is the top of the plate.
        ref_z = lid.knob['base_top'] - LID_THICKNESS

    with step(r, 'open_lid') as s:
        # Target position for the knob center when open.
        open_knob_xy = lid_start_center + slide_dir * LID_OPEN_DIST
        
        # We define the Place by the underside of the lid.
        # The knob center is shifted from the reference point.
        # The library's pick_for and place_at handle this if we are careful.
        # Use place_at for the reference point.
        # Reference point (underside middle) is approx plate_center.
        open_ref_xy = plate_center + slide_dir * LID_OPEN_DIST
        open_place = place_at(open_ref_xy, z=ref_z)
        
        # Grasp the lid by the knob. Use a very small lift to avoid tilting/dragging the box.
        # 'at=top' ensures we grab the knob.
        held_lid, why = pick_for(r, lid, open_place, at='top', lift=0.002)
        if held_lid is None:
            return s.fail(why)
        
        # Linear movement to slide the lid out.
        # move_object uses the TCP to move the held part.
        # We calculate the goal pose for the reference point.
        goal_pose = open_place.poses(held_lid)[0]
        move_object(r, held_lid, goal_pose, T=2.0)
        
        # Release and fold away.
        let_go(r, held_lid)

    with step(r, 'get_block') as s:
        # Look again to find the target block now revealed.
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
        dest = place_on(pedestal, target_block)
        held_block, why = pick_for(r, target_block, dest)
        if held_block is None:
            return s.fail(why)
            
        why_put = put(r, held_block, dest)
        if why_put:
            return s.fail(why_put)

    with step(r, 'close_lid') as s:
        # Find the lid again.
        sc = see(r)
        lid_open = sc.find('lid')
        if lid_open is None:
            return s.fail('perception')

        # Return the reference point to its original position.
        closed_ref_xy = plate_center
        closed_place = place_at(closed_ref_xy, z=ref_z)
        
        # Grasp the lid knob and slide it closed.
        held_lid_close, why = pick_for(r, lid_open, closed_place, at='top', lift=0.002)
        if held_lid_close is None:
            return s.fail(why)
            
        goal_pose_closed = closed_place.poses(held_lid_close)[0]
        move_object(r, held_lid_close, goal_pose_closed, T=2.0)
        
        let_go(r, held_lid_close)

    return None
