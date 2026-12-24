from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    The robot is an SO-101 (5-axis).
    """

    # --- 1. Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        
        # Stove is a flat slab, could be 'tray' or 'block'
        stove = sc.find('tray')
        if stove is None:
            stove = sc.find('block')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        # Burner is a black disc on the stove.
        # Since it's 3mm tall and 6-7cm across, it fits the 'disc' definition.
        burner = sc.find('disc')
        if burner is None:
            # Fallback: look for a disc near the stove center
            burner = sc.find('disc', near=stove.center)
            
        # Knob is a dark grey object with a grip bar. Likely 'block'.
        # We exclude the stove itself.
        knob = sc.find('block', exclude=(stove,))
        if knob is None:
            knob = sc.find('block', near=stove.center)
            
        if burner is None or knob is None:
            return s.fail('perception')

        # To find the mark (red dot) and pointer (white nose), we need the raw look.
        # Based on the previous crash, P is (N, 3). 
        # We assume rgb is also (N, 3) such that rgb[i] is the color of point P[i].
        rgb, P = r.look(VIEW)
        
        # Ensure rgb and P are numpy arrays and have the same length
        rgb = np.array(rgb)
        P = np.array(P)
        
        # Filter points that are on the stove surface (approximate height)
        stove_top = stove.top
        on_stove_mask = np.abs(P[:, 2] - stove_top) < 0.015
        S_rgb = rgb[on_stove_mask]
        S_P = P[on_stove_mask]
        
        if len(S_rgb) < 10:
            return s.fail('perception')

        # Find the red mark (High R, Low G, Low B)
        # Relaxing the mask to be robust across different lighting/colors
        red_mask = (S_rgb[:, 0] > 120) & (S_rgb[:, 1] < 120) & (S_rgb[:, 2] < 120)
        mark_pts = S_P[red_mask]
        if len(mark_pts) < 3:
            # Try a broader mask
            red_mask = (S_rgb[:, 0] > 100) & (S_rgb[:, 1] < 150) & (S_rgb[:, 2] < 150)
            mark_pts = S_P[red_mask]
            if len(mark_pts) < 3:
                return s.fail('perception')
        mark_center = np.mean(mark_pts, axis=0)[:2]
        
        # Find the white pointer nose (High R, G, B)
        white_mask = (S_rgb[:, 0] > 180) & (S_rgb[:, 1] > 180) & (S_rgb[:, 2] > 180)
        white_pts = S_P[white_mask]
        
        # The pointer is the white point closest to the knob's center
        if len(white_pts) > 0:
            dists = np.linalg.norm(white_pts[:, :2] - knob.center, axis=1)
            pointer_pt = white_pts[np.argmin(dists)][:2]
            pointer_dir = pointer_pt - knob.center
            pointer_dir /= np.linalg.norm(pointer_dir)
        else:
            # Fallback: assume pointer is pointing roughly towards the base
            # (Common starting state for the pointer is OFF, towards front edge)
            pointer_dir = -knob.center / np.linalg.norm(knob.center)

        s.note(pot=pot.center, burner=burner.center, knob=knob.center, mark=mark_center)

    # --- 2. Place pot on burner ---
    with step(r, 'place_pot') as s:
        # Burner is 3mm tall, stove is 12-16mm tall.
        # place_at z is the height of the pot's underside.
        # The burner's top is at stove.top + 0.003.
        dest_pot = place_at(burner.center, z=stove.top + 0.003)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
            
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # --- 3. Turn knob to mark ---
    with step(r, 'turn_knob') as s:
        # Pointer direction in radians
        current_ptr_az = math.atan2(pointer_dir[1], pointer_dir[0])
        # Direction from knob center to mark
        target_ptr_az = math.atan2(mark_center[1] - knob.center[1], mark_center[0] - knob.center[0])
        
        # Shortest angular distance to rotate
        delta_theta = math.atan2(math.sin(target_ptr_az - current_ptr_az), 
                                 math.cos(target_ptr_az - current_ptr_az))
        
        # Grab the knob bar. The bar is aligned with the pointer.
        # We grab at a radius of ~1.5cm from the center.
        radius = 0.015
        grasp_pos = knob.center + radius * pointer_dir
        # The jaws should be perpendicular to the pointer direction to grip the bar.
        grasp_az = current_ptr_az + math.pi/2
        
        # Planning the grasp for the knob
        grip_z = stove.top + 0.015  # Middle of the grip bar
        grasp_plan = plan_grasp(r, center=grasp_pos, width=0.02, top=grip_z, az=grasp_az)
        
        # Move to approach and grab the knob
        r.move_line(grasp_pos + np.array([0, 0, 0.05]), topdown_R(grasp_az), T=1.0)
        r.move_line(grasp_plan.pose.p, grasp_plan.pose.R, T=0.5)
        grab(r, grasp_plan)
        r.hold(0.2)
        
        # Rotate the knob along a circular arc
        # We divide the rotation into steps to maintain control and avoid singularities.
        num_steps = 8
        for i in range(1, num_steps + 1):
            theta_curr = current_ptr_az + (i / num_steps) * delta_theta
            
            # Current TCP position on the arc
            pos_curr = knob.center + radius * np.array([math.cos(theta_curr), math.sin(theta_curr)])
            pos_curr = np.append(pos_curr, grasp_plan.pose.p[2])
            
            # Tool orientation remains perpendicular to the pointer's current angle
            rot_curr = topdown_R(theta_curr + math.pi/2)
            
            r.move_line(pos_curr, rot_curr, T=0.5)
            
        r.open(0.05)
        r.home()

    return None

ACTION: TEST
