from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Strategy:
    1. Use see(r) to find the pot (cup) and the stove (tray or block).
    2. Use r.look() to get aligned RGB and Point Cloud data.
    3. Identify the red mark, the burner, the knob, and the pointer based on color 
       and height on the stove surface.
    4. Pick the pot and place it on the burner.
    5. Grasp the knob's grip bar and rotate it until the pointer aligns with the mark.
    """

    # --- 1. Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        # The stove is a flat rectangular object, likely seen as a tray or block
        stove = sc.find('tray')
        if stove is None:
            stove = sc.find('block')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        # Get raw image and points for precise color-based feature detection
        # rgb: (H, W, 3), P: (H, W, 3)
        rgb, P = r.look(VIEW)
        
        # Filter points on the stove surface
        stove_top = stove.top
        on_stove_mask = (np.abs(P[:, :, 2] - stove_top) < 0.01)
        
        # Find the red mark (High R, Low G, Low B)
        red_mask = (rgb[:, :, 0] > 120) & (rgb[:, :, 1] < 100) & (rgb[:, :, 2] < 100)
        mark_pts = P[red_mask & on_stove_mask]
        if len(mark_pts) < 5:
            return s.fail('perception')
        mark_center = np.mean(mark_pts, axis=0)[:2]
        
        # Find dark grey/black points (R, G, B all low)
        dark_mask = (rgb[:, :, 0] < 100) & (rgb[:, :, 1] < 100) & (rgb[:, :, 2] < 100)
        dark_pts = P[dark_mask & on_stove_mask]
        if len(dark_pts) < 20:
            return s.fail('perception')
            
        # Separate dark points into Burner and Knob clusters
        # Use the furthest points to seed the two clusters
        c_all = np.mean(dark_pts, axis=0)
        dists_all = np.linalg.norm(dark_pts - c_all, axis=1)
        seed1 = dark_pts[np.argmax(dists_all)]
        dists_seed1 = np.linalg.norm(dark_pts - seed1, axis=1)
        seed2 = dark_pts[np.argmax(dists_seed1)]
        
        d1 = np.linalg.norm(dark_pts - seed1, axis=1)
        d2 = np.linalg.norm(dark_pts - seed2, axis=1)
        cluster1 = dark_pts[d1 < d2]
        cluster2 = dark_pts[d2 < d1]
        
        # Burner is the larger cluster (radius 3-3.5cm vs knob radius ~1.5cm)
        if len(cluster1) > len(cluster2):
            burner_pts, knob_pts = cluster1, cluster2
        else:
            burner_pts, knob_pts = cluster2, cluster1
            
        burner_center = np.mean(burner_pts, axis=0)[:2]
        knob_center = np.mean(knob_pts, axis=0)[:2]
        
        # Find the white pointer nose (High R, G, B)
        white_mask = (rgb[:, :, 0] > 180) & (rgb[:, :, 1] > 180) & (rgb[:, :, 2] > 180)
        white_pts = P[white_mask & on_stove_mask]
        
        if len(white_pts) < 5:
            # Fallback: Pointer is usually near the front edge (pointing towards base)
            pointer_dir = -knob_center / np.linalg.norm(knob_center)
        else:
            white_center = np.mean(white_pts, axis=0)[:2]
            pointer_dir = white_center - knob_center
            pointer_dir /= np.linalg.norm(pointer_dir)

        s.note(pot=pot.center, burner=burner_center, knob=knob_center, mark=mark_center)

    # --- 2. Place pot on burner ---
    with step(r, 'place_pot') as s:
        # Burner is 3mm tall
        dest_pot = place_at(burner_center, z=stove_top + 0.003)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
            
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # --- 3. Turn knob to mark ---
    with step(r, 'turn_knob') as s:
        # Current pointer angle vs target angle
        current_ptr_az = math.atan2(pointer_dir[1], pointer_dir[0])
        target_ptr_az = math.atan2(mark_center[1] - knob_center[1], mark_center[0] - knob_center[0])
        
        # Calculate shortest rotation (normalized to -pi, pi)
        delta_theta = math.atan2(math.sin(target_ptr_az - current_ptr_az), 
                                 math.cos(target_ptr_az - current_ptr_az))
        
        # Grasp the knob bar on the side opposite the pointer
        # The bar is along the pointer_dir.
        grasp_radius = 0.022 
        grasp_az = current_ptr_az + math.pi
        grasp_pos = knob_center + grasp_radius * np.array([math.cos(grasp_az), math.sin(grasp_az)])
        
        # To grip the bar (along pointer_dir), jaws must close perpendicular to it
        grasp_plan_az = current_ptr_az + math.pi/2
        
        # Grip height: The bar is ~15mm tall on a 6mm base
        grip_z = stove_top + 0.015
        
        # Plan the grasp (width approx 2cm for the bar)
        grasp_plan = plan_grasp(r, center=grasp_pos, width=0.02, top=grip_z, az=grasp_plan_az)
        
        # Approach and grab
        r.move_line(grasp_pos + np.array([0, 0, 0.03]), topdown_R(grasp_plan_az), T=1.0)
        r.move_line(grasp_plan.pose.p, grasp_plan.pose.R, T=0.5)
        grab(r, grasp_plan)
        r.hold(0.2)
        
        # Rotate the knob along a circular arc
        # The tool orientation should rotate with the knob to maintain a good grip
        num_steps = 8
        for i in range(1, num_steps + 1):
            theta_curr = current_ptr_az + (i / num_steps) * delta_theta
            # New grip position
            curr_grasp_az = theta_curr + math.pi
            p_curr = knob_center + grasp_radius * np.array([math.cos(curr_grasp_az), math.sin(curr_grasp_az)])
            # New tool orientation (perpendicular to bar)
            r_curr = topdown_R(theta_curr + math.pi/2)
            r.move_line(p_curr + np.array([0, 0, 0]), r_curr, T=0.5)
            
        r.open(0.05)
        r.home()

    return None

ACTION: TEST
