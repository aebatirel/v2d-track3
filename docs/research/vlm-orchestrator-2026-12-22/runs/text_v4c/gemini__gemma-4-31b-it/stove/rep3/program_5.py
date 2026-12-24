from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner of a toy stove and turn the knob to the red mark.
    """
    # 1. Perception Phase
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Pot: Open cylinder (cup)
        pot = sc.find('cup')
        # Stove: Flat toy stove top (tray)
        stove = sc.find('tray')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        # Burner: Black disc on the stove top. 
        # There might be multiple discs (burner and knob base). The burner is the larger one.
        discs = sc.all('disc')
        if not discs:
            return s.fail('perception')
        burner = max(discs, key=lambda d: d.radius)
        
        # The red mark: Small red dot on the stove.
        P = np.array(sc.P)
        rgb = np.array(sc.rgb)
        if len(P) == 0:
            return s.fail('perception')

        # Mask for red points (R high, G low, B low)
        mask_red = (rgb[:, 0] > 150) & (rgb[:, 1] < 110) & (rgb[:, 2] < 110)
        red_pts = P[mask_red][:, :2]
        if len(red_pts) < 5:
            return s.fail('perception')
        mark_center = np.mean(red_pts, axis=0)
        
        # Knob: Dark grey base with white pointer.
        # We look for a black/dark grey cluster on the stove that is not the burner.
        mask_stove = np.linalg.norm(P[:, :2] - np.array(stove.center), axis=1) < 0.15
        mask_black = (rgb[:, 0] < 110) & (rgb[:, 1] < 110) & (rgb[:, 2] < 110) & mask_stove
        black_pts = P[mask_black][:, :2]
        if len(black_pts) < 10:
            return s.fail('perception')
        
        # Separate black points into burner and knob
        dist_to_burner = np.linalg.norm(black_pts - np.array(burner.center), axis=1)
        knob_pts = black_pts[dist_to_burner > 0.05] # Points not belonging to the burner
        if len(knob_pts) < 10:
            return s.fail('perception')
        knob_center = np.mean(knob_pts, axis=0)
        
        # Pointer: White nose sticking out from the knob's rim.
        mask_white = (rgb[:, 0] > 180) & (rgb[:, 1] > 180) & (rgb[:, 2] > 180) & mask_stove
        white_pts = P[mask_white][:, :2]
        if len(white_pts) < 5:
            return s.fail('perception')
        
        # The pointer is the white cluster nearest the knob center.
        dist_white_to_knob = np.linalg.norm(white_pts - knob_center, axis=1)
        pointer_pts = white_pts[dist_white_to_knob < 0.05]
        if len(pointer_pts) < 5:
            return s.fail('perception')
        pointer_center = np.mean(pointer_pts, axis=0)
        
        s.note(burner=burner.center, mark=mark_center, knob=knob_center, pointer=pointer_center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # The burner is 3mm tall, the pot is a cup.
        dest = place_on(burner, pot, gap=0.001)
        held_pot, why = pick_for(r, pot, dest)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        # Calculate rotation
        curr_az = math.atan2(pointer_center[1] - knob_center[1], pointer_center[0] - knob_center[0])
        target_az = math.atan2(mark_center[1] - knob_center[1], mark_center[0] - knob_center[0])
        delta_theta = wrap(target_az - curr_az)
        s.note(delta_theta=delta_theta)
        
        # Grasp the knob by its grip bar.
        # Bar is ~12-15mm tall, base is 6mm. Total height ~20mm.
        knob_grasp_z = stove.top + 0.015
        # The grip bar is aligned with the pointer. To grasp across it, az = pointer_az + pi/2.
        grasp_az = curr_az + math.pi/2
        
        # Bar thickness is ~8mm. We use 0.01 as a safe width.
        plan = plan_grasp(r, center=knob_center, width=0.01, top=knob_grasp_z, az=grasp_az)
        held_knob = grab(r, plan)
        if held_knob is None:
            return s.fail('grasp_miss')
        
        # Move the knob in an arc.
        p_start = r.tcp()
        v_start = np.array(p_start[:2]) - knob_center
        R_start = r.q # Not used, will use topdown_R
        
        # Arc movement
        num_steps = 8
        for i in range(1, num_steps + 1):
            angle = delta_theta * (i / num_steps)
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            
            # Rotate the offset vector
            v_rot = np.array([
                v_start[0] * cos_a - v_start[1] * sin_a,
                v_start[0] * sin_a + v_start[1] * cos_a
            ])
            
            p_new = np.array([knob_center[0] + v_rot[0], knob_center[1] + v_rot[1], p_start[2]])
            # Maintain orientation relative to the center (tangential)
            # topdown_R expects azimuth of the arm's local X axis.
            new_az = math.atan2(v_rot[1], v_rot[0]) + math.pi/2
            r.move_line(p_new, topdown_R(new_az), T=0.6)
            
        let_go(r, held_knob)

    return None

ACTION: TEST

