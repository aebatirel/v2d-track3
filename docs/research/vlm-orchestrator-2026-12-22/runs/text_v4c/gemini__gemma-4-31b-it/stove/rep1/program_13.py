from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    The stove is a flat slab, the burner is a black disc on it, and the knob
    is a dark grey cylinder with a grip bar and a white pointer.
    """

    # --- 1. Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        
        # Stove is a flat slab, likely seen as 'tray' or 'block'
        stove = sc.find('tray')
        if stove is None:
            stove = sc.find('block')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        # To find the burner, knob, and mark, we look at the raw camera data
        # because these small parts might be merged into the stove part.
        rgb, P = r.look(VIEW)
        rgb = np.array(rgb)
        P = np.array(P)
        
        # Define a mask for points on the stove surface
        # The stove is about 12-16mm thick.
        stove_top = stove.top
        on_stove_mask = np.abs(P[:, 2] - stove_top) < 0.01
        S_rgb = rgb[on_stove_mask]
        S_P = P[on_stove_mask]
        
        if len(S_rgb) < 10:
            return s.fail('perception')

        # 1.1 Find the red mark
        # Red mask: High R, Low G, Low B
        red_mask = (S_rgb[:, 0] > 140) & (S_rgb[:, 1] < 110) & (S_rgb[:, 2] < 110)
        mark_pts = S_P[red_mask]
        if len(mark_pts) < 5:
            # Try a more lenient mask
            red_mask = (S_rgb[:, 0] > 120) & (S_rgb[:, 1] < 140) & (S_rgb[:, 2] < 140)
            mark_pts = S_P[red_mask]
            if len(mark_pts) < 5:
                return s.fail('perception')
        mark_center = np.mean(mark_pts, axis=0)[:2]
        
        # 1.2 Find the burner (black disc)
        # Black mask: Low R, G, B
        black_mask = (S_rgb[:, 0] < 60) & (S_rgb[:, 1] < 60) & (S_rgb[:, 2] < 60)
        black_pts = S_P[black_mask]
        if len(black_pts) < 10:
            # Fallback: Use known offset from stove center if not found
            # (though we should try to find it)
            burner_center = np.array([stove.center[0], stove.center[1]])
        else:
            # Use outline_circle to find the burner's center
            # We only need the xy coordinates
            circle = outline_circle(black_pts[:, :2])
            if circle:
                burner_center = circle.center
            else:
                burner_center = np.mean(black_pts, axis=0)[:2]
        
        # 1.3 Find the knob (points above stove surface, excluding pot)
        # Knob is dark grey, base height 6mm, grip bar 15mm.
        # We look for points between stove_top + 5mm and stove_top + 25mm.
        above_stove_mask = (P[:, 2] > stove_top + 0.005) & (P[:, 2] < stove_top + 0.025)
        # Filter points by proximity to stove (since the pot is also above stove)
        # Stove center is the middle; the knob is roughly 5-8cm from it.
        knob_pts_candidates = P[above_stove_mask]
        knob_rgb_candidates = rgb[above_stove_mask]
        
        # The pot is usually the largest object; the knob is small.
        # We find the cluster that is NOT the pot.
        # Pot is at pot.center.
        dist_to_pot = np.linalg.norm(knob_pts_candidates[:, :2] - pot.center, axis=1)
        knob_mask = dist_to_pot > 0.05
        knob_pts = knob_pts_candidates[knob_mask]
        knob_rgb = knob_rgb_candidates[knob_mask]
        
        if len(knob_pts) < 10:
            return s.fail('perception')
        
        knob_center = np.mean(knob_pts, axis=0)[:2]
        
        # 1.4 Find the white pointer nose on the knob
        # White mask: High R, G, and B
        white_mask = (knob_rgb[:, 0] > 180) & (knob_rgb[:, 1] > 180) & (knob_rgb[:, 2] > 180)
        white_pts = knob_pts[white_mask]
        
        if len(white_pts) > 0:
            # The pointer is the white point furthest from the knob's center
            dists = np.linalg.norm(white_pts[:, :2] - knob_center, axis=1)
            pointer_pt = white_pts[np.argmax(dists)][:2]
            pointer_dir = pointer_pt - knob_center
            pointer_dir /= np.linalg.norm(pointer_dir)
        else:
            # Fallback: the pointer starts near OFF (facing front edge of stove)
            # Stove front edge faces the arm, so pointer_dir is roughly [0, -1]
            # But since the stove can be rotated, we use the vector from knob to center?
            # Actually, OFF is towards the front edge. 
            # The stove's normal or axis might help.
            pointer_dir = np.array([0, -1])

        s.note(pot=pot.center, burner=burner_center, knob=knob_center, mark=mark_center)

    # --- 2. Place pot on burner ---
    with step(r, 'place_pot') as s:
        # The burner's top is roughly 3mm above the stove top.
        dest_pot = place_at(burner_center, z=stove.top + 0.003)
        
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
        target_ptr_az = math.atan2(mark_center[1] - knob_center[1], mark_center[0] - knob_center[0])
        
        # Shortest angular distance to rotate
        delta_theta = math.atan2(math.sin(target_ptr_az - current_ptr_az), 
                                 math.cos(target_ptr_az - current_ptr_az))
        
        # Grab the knob bar. The bar is aligned with the pointer.
        # Radius to grip the bar: base is ~3cm, bar is just outside the base.
        radius = 0.020 
        # Grip the bar on the pointer side
        grasp_pos = knob_center + radius * pointer_dir
        # Jaws should be perpendicular to the pointer to grip the bar
        grasp_az = current_ptr_az + math.pi/2
        
        # Use a mid-height grip for the bar (base is 6mm, bar is 15mm)
        grip_z = stove.top + 0.012 
        grasp_plan = plan_grasp(r, center=grasp_pos, width=0.02, top=grip_z, az=grasp_az)
        
        # Approach and grab
        r.move_line(grasp_pos + np.array([0, 0, 0.05]), topdown_R(grasp_az), T=1.0)
        r.move_line(grasp_plan.pose.p, grasp_plan.pose.R, T=0.5)
        grab(r, grasp_plan)
        r.hold(0.2)
        
        # Rotate the knob.
        # We use a small number of steps to move the arm along the arc.
        num_steps = 8
        for i in range(1, num_steps + 1):
            theta_curr = current_ptr_az + (i / num_steps) * delta_theta
            
            # Update position on the arc
            pos_curr = knob_center + radius * np.array([math.cos(theta_curr), math.sin(theta_curr)])
            pos_curr_3d = np.append(pos_curr, grasp_plan.pose.p[2])
            
            # Update orientation: jaws stay perpendicular to the pointer
            rot_curr = topdown_R(theta_curr + math.pi/2)
            
            r.move_line(pos_curr_3d, rot_curr, T=0.6)
            
        r.open(0.05)
        r.home()

    return None

