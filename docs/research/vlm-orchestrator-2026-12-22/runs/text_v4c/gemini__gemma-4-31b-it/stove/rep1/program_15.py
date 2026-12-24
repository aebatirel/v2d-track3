from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    1. Identify the pot, stove, burner, and knob.
    2. Locate the red mark and the white pointer on the knob using RGB and depth data.
    3. Place the pot on the burner.
    4. Rotate the knob until the pointer aligns with the red mark.
    """

    # --- 1. Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        
        # Stove top is likely a 'tray' or 'block'
        stove = sc.find('tray')
        if stove is None:
            stove = sc.find('block')
        
        # Burner is a black disc
        burner = sc.find('disc')
        
        # Knob is a block (not the stove)
        knob = sc.find('block', exclude=(stove,))
        
        if pot is None or stove is None or burner is None or knob is None:
            return s.fail('perception')
        
        burner_center = np.array(burner.center)
        knob_center = np.array(knob.center)
        
        # Find the red mark and white pointer
        rgb, P_raw = r.look(VIEW)
        rgb = np.array(rgb)
        P = np.array(P_raw)
        # P usually comes as (H, W, 3) or (N, 3). Ensure it is (H, W, 3)
        if P.ndim == 2:
            P = P.reshape(rgb.shape[0], rgb.shape[1], 3)
        
        # Red Mark: filter for red pixels on the stove top height
        # Red: R high, G and B low
        red_mask = (rgb[:, :, 0] > 150) & (rgb[:, :, 1] < 120) & (rgb[:, :, 2] < 120)
        red_coords = np.argwhere(red_mask)
        if len(red_coords) < 5:
            return s.fail('perception')
        
        # Get the centroid of red points in 3D
        red_pts_3d = []
        for y, x in red_coords:
            pt = P[y, x]
            if not np.any(np.isnan(pt)):
                red_pts_3d.append(pt)
        
        if not red_pts_3d:
            return s.fail('perception')
        mark_center = np.mean(red_pts_3d, axis=0)
        
        # White Pointer: filter for white pixels near the knob center
        white_mask = (rgb[:, :, 0] > 200) & (rgb[:, :, 1] > 200) & (rgb[:, :, 2] > 200)
        white_coords = np.argwhere(white_mask)
        
        white_pts_3d = []
        for y, x in white_coords:
            pt = P[y, x]
            if not np.any(np.isnan(pt)):
                # Only keep points near the knob
                if np.linalg.norm(pt[:2] - knob_center) < 0.05:
                    white_pts_3d.append(pt)
        
        if not white_pts_3d:
            # Fallback: pointer starts near OFF (towards arm)
            pointer_dir_world = np.array([-1.0, 0.0])
        else:
            white_pts_3d = np.array(white_pts_3d)
            # The pointer nose is the point furthest from the knob center
            dists = np.linalg.norm(white_pts_3d[:, :2] - knob_center, axis=1)
            nose_pt = white_pts_3d[np.argmax(dists)]
            pointer_dir_world = nose_pt[:2] - knob_center
            pointer_dir_world /= np.linalg.norm(pointer_dir_world)

        s.note(pot=pot.center, burner=burner_center, knob=knob_center, mark=mark_center)

    # --- 2. Place pot on burner ---
    with step(r, 'place_pot') as s:
        # Reference point of pot (underside) goes to burner top + gap
        dest_pot = place_at(burner_center, z=stove.top + 0.003)
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # --- 3. Turn knob to mark ---
    with step(r, 'turn_knob') as s:
        # Calculate angles relative to knob center
        current_ptr_az = math.atan2(pointer_dir_world[1], pointer_dir_world[0])
        target_ptr_az = math.atan2(mark_center[1] - knob_center[1], mark_center[0] - knob_center[0])
        
        # Shortest path rotation
        delta_theta = math.atan2(math.sin(target_ptr_az - current_ptr_az), 
                                 math.cos(target_ptr_az - current_ptr_az))
        
        # Grasp the knob bar at the opposite end of the pointer for better leverage
        # Radius of knob base is ~1.6 cm, bar extends a bit more
        R_grasp = 0.022 
        grasp_az = current_ptr_az + math.pi
        grasp_pos = knob_center + R_grasp * np.array([math.cos(grasp_az), math.sin(grasp_az)])
        
        # Grip height (knob top is ~1.5cm above stove)
        grip_z = stove.top + 0.012
        
        # Plan a top-down grasp on the bar
        # The bar is oriented along current_ptr_az
        grasp_plan = plan_grasp(r, center=grasp_pos, width=0.03, top=grip_z, az=grasp_az + math.pi/2)
        
        # Move to grasp and grab
        r.move_line(np.append(grasp_pos, grip_z + 0.04), topdown_R(grasp_plan.pose.R), T=1.0)
        r.move_line(grasp_plan.pose.p, grasp_plan.pose.R, T=0.5)
        grab(r, grasp_plan)
        r.hold(0.2)
        
        # Rotate the knob in steps to avoid slipping
        num_steps = 5
        for i in range(1, num_steps + 1):
            theta_step = current_ptr_az + (i / num_steps) * delta_theta
            # Update grasp position based on new angle
            pos_curr = knob_center + R_grasp * np.array([math.cos(theta_step + math.pi), 
                                                       math.sin(theta_step + math.pi)])
            pos_curr_3d = np.append(pos_curr, grasp_plan.pose.p[2])
            # Keep the gripper perpendicular to the bar
            rot_curr = topdown_R(theta_step + math.pi/2 + math.pi)
            r.move_line(pos_curr_3d, rot_curr, T=0.8)
            
        r.open(0.05)
        r.home()

    return None

ACTION: TEST
