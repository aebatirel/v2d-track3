from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Identify the lid and the pedestal.
    2. Calculate the sliding direction (plate center to knob center).
    3. Open the lid by grasping the knob and moving linearly.
    4. Pick the block from inside and place it on the pedestal.
    5. Close the lid by moving it back linearly.
    """

    # Constants
    LID_OPEN_DIST = 0.082  # Average slide distance
    LID_THICKNESS = 0.004   # 4 mm

    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        # At the start, the block inside is hidden; the pedestal is the only 'block'.
        pedestal = sc.find('block')
        
        if lid is None or pedestal is None:
            return s.fail('perception')
        
        # The reference point of a lid is the middle of the plate's underside.
        # lid.knob['base_top'] is the top of the plate.
        ref_z = lid.knob['base_top'] - LID_THICKNESS
        plate_pts = lid.P[:, :2]
        plate_center = np.mean(plate_pts, axis=0)
        
        # The lid slides out over the end that the knob is near.
        # Vector from plate center to knob center defines the sliding direction.
        slide_dir = np.array(lid.center) - plate_center
        slide_dir /= np.linalg.norm(slide_dir)
        
        # Store start positions to ensure we can close it accurately.
        lid_start_plate_center = plate_center.copy()

    with step(r, 'open_lid') as s:
        # To avoid 'later_unreachable' in pick_for, we use a Place at the current location.
        # This tells pick_for to find a grasp that can at least reach the current pose.
        start_place = place_at(lid_start_plate_center, z=ref_z)
        
        # Grasp the lid by the knob (at='top' on a lid refers to the knob).
        held_lid, why = pick_for(r, lid, start_place, at='top', lift=0.005)
        if held_lid is None:
            return s.fail(why)
        
        # Perform a purely linear move to slide the lid out.
        # We move the TCP by the open distance along the slide direction.
        current_tcp = r.tcp()
        target_tcp = current_tcp + slide_dir * LID_OPEN_DIST
        
        # move_line ensures a straight trajectory to avoid dragging the box.
        r.move_line(target_tcp, current_tcp[2:], T=2.0) # simplified orientation
        # Correction: r.move_line takes (p, R, T). Use current TCP rotation.
        r.move_line(target_tcp, r.tcp_R(), T=2.0)
        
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
        dest = place_on(pedestal, target_block)
        held_block, why = pick_for(r, target_block, dest)
        if held_block is None:
            return s.fail(why)
            
        why_put = put(r, held_block, dest)
        if why_put:
            return s.fail(why_put)

    with step(r, 'close_lid') as s:
        # Find the open lid again.
        sc = see(r)
        lid_open = sc.find('lid')
        if lid_open is None:
            return s.fail('perception')

        # Grasp the knob again.
        # Use current position as the place to avoid reachability issues with far goals.
        current_plate_center = np.mean(lid_open.P[:, :2], axis=0)
        close_start_place = place_at(current_plate_center, z=ref_z)
        
        held_lid_close, why = pick_for(r, lid_open, close_start_place, at='top', lift=0.005)
        if held_lid_close is None:
            return s.fail(why)
            
        # Move the lid back to the original starting position.
        # We calculate the vector from current position back to start.
        current_tcp = r.tcp()
        # The distance to move back is the current displacement.
        current_disp = current_plate_center - lid_start_plate_center
        target_tcp = current_tcp - current_disp
        
        r.move_line(target_tcp, r.tcp_R(), T=2.0)
        
        let_go(r, held_lid_close)

    return None

