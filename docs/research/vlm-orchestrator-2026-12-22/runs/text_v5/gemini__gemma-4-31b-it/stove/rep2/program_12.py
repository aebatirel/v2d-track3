from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Strategy:
    1. Perception:
       - Identify the pot (cup) and the stove (the other large part).
       - Since the burner, knob, and mark are small and often merged into the stove
         in the 'see' output, use the RGB point cloud to find them by color:
         - Red points -> Mark
         - Black points -> Burner
         - Dark Grey points + Height -> Knob
         - White points on Knob -> Pointer nose
    2. Pot Movement:
       - Place the pot on the identified burner center.
    3. Knob Rotation:
       - Grasp the knob using a planned grasp at the knob's center.
       - Rotate the knob from the current pointer direction to the mark's direction.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Pot
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
        
        # 2. Stove
        all_parts = sc.all()
        if pot in all_parts:
            all_parts.remove(pot)
        if not all_parts:
            return s.fail('perception')
        
        # Stove is the largest remaining part
        all_parts.sort(key=lambda p: (p.length * p.width) if (p.length and p.width) else 0, reverse=True)
        stove = all_parts[0]
        
        # 3. Find features using RGB and P
        P = sc.P
        rgb = sc.rgb
        
        # Filter points that belong to the stove's approximate region
        # stove.center is xy, stove.length/width are dimensions
        mask = (P[:, 0] >= stove.center[0] - stove.length/2 - 0.02) & \
               (P[:, 0] <= stove.center[0] + stove.length/2 + 0.02) & \
               (P[:, 1] >= stove.center[1] - stove.width/2 - 0.02) & \
               (P[:, 1] <= stove.center[1] + stove.width/2 + 0.02)
        P_s = P[mask]
        rgb_s = rgb[mask]
        
        if len(P_s) == 0:
            return s.fail('perception')

        # Mark: Red points (R >> G, B)
        mark_mask = (rgb_s[:, 0] > 120) & (rgb_s[:, 0] > rgb_s[:, 1] + 30) & (rgb_s[:, 0] > rgb_s[:, 2] + 30)
        mark_pts = P_s[mark_mask]
        if len(mark_pts) < 5:
            return s.fail('perception')
        mark_center = np.mean(mark_pts[:, :2], axis=0)
        
        # Burner: Black points (R, G, B all low)
        burner_mask = (rgb_s[:, 0] < 60) & (rgb_s[:, 1] < 60) & (rgb_s[:, 2] < 60)
        burner_pts = P_s[burner_mask]
        if len(burner_pts) < 10:
            return s.fail('perception')
        # Burner is the largest black cluster (the knob base is also dark)
        # For simplicity, we use the mean of black points; we'll refine later if needed
        burner_center = np.mean(burner_pts[:, :2], axis=0)
        
        # Knob: Dark grey and taller than the burner
        # Use height to separate knob from burner
        knob_mask = (rgb_s[:, 0] < 110) & (abs(rgb_s[:, 0] - rgb_s[:, 1]) < 30) & (P_s[:, 2] > stove.top + 0.005)
        knob_pts = P_s[knob_mask]
        if len(knob_pts) < 5:
            return s.fail('perception')
        knob_center = np.mean(knob_pts[:, :2], axis=0)
        
        # Pointer Nose: White points on the knob
        nose_mask = (rgb_s[:, 0] > 180) & (rgb_s[:, 1] > 180) & (rgb_s[:, 2] > 180) & \
                    (np.linalg.norm(P_s[:, :2] - knob_center, axis=1) < 0.04)
        nose_pts = P_s[nose_mask]
        if len(nose_pts) < 5:
            # Fallback: use the point furthest from knob center among high-Z points
            nose_pts = knob_pts[np.argmax(np.linalg.norm(knob_pts[:, :2] - knob_center, axis=1))]
            nose_pts = np.array([nose_pts])
        nose_center = np.mean(nose_pts[:, :2], axis=0)

    # Phase 1: Place Pot on Burner
    with step(r, 'place_pot') as s:
        # Use place_at since burner is a coordinate, not a Part object
        dest_pot = place_at(burner_center, z=stove.top + 0.003)
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # Phase 2: Turn Knob to Mark
    with step(r, 'turn_knob') as s:
        # Current pointer direction: vector from knob center to nose center
        curr_dir = nose_center - knob_center
        # Target pointer direction: vector from knob center to mark center
        target_dir = mark_center - knob_center
        
        curr_phi = math.atan2(curr_dir[1], curr_dir[0])
        target_phi = math.atan2(target_dir[1], target_dir[0])
        
        # Shortest angular distance to rotate
        delta_phi = (target_phi - curr_phi + math.pi) % (2 * math.pi) - math.pi
        
        # Grasp the knob. We use a manual grasp because the knob isn't a separate Part.
        # The knob's base is ~3cm across.
        knob_top = stove.top + 0.015 
        grasp_plan = plan_grasp(r, center=knob_center, width=0.035, top=knob_top, floor=stove.top)
        
        # Pick up the knob
        r.move_line(np.r_[knob_center, knob_top + 0.05], topdown_R(grasp_plan.az), T=1.0)
        held_knob = r.grab(grasp_plan)
        if held_knob is None:
            return s.fail('grasp_miss')

        # Rotate the knob in an arc
        p_start = r.tcp()
        rel_vec_xy = p_start[:2] - knob_center
        initial_az = grasp_plan.az
        
        num_steps = 15
        for i in range(1, num_steps + 1):
            theta = delta_phi * (i / num_steps)
            
            cos_t, sin_t = math.cos(theta), math.sin(theta)
            rot_mat_2d = np.array([[cos_t, -sin_t], [sin_t, cos_t]])
            new_rel_xy = rot_mat_2d @ rel_vec_xy
            
            target_p = np.r_[knob_center[0] + new_rel_xy[0], knob_center[1] + new_rel_xy[1], p_start[2]]
            target_R = topdown_R(initial_az + theta)
            r.move_line(target_p, target_R, T=0.2)
            
        r.open(0.06)
        r.home()

    return None

ACTION: TEST
