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
        
        # Pot: Open cylinder is identified as 'cup'
        pot = sc.find('cup')
        # Stove: Flat toy stove top is likely a 'tray' or 'block'
        stove = sc.find('tray') or sc.find('block')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        # Burner and Knob base are both discs.
        # Burner: radius 3.0-3.5 cm. Knob base: 1.4-1.7 cm.
        discs = sc.all('disc')
        if len(discs) < 2:
            return s.fail('perception')
        
        # The burner is the larger disc, the knob is the smaller one.
        burner = max(discs, key=lambda d: d.radius)
        knob_part = min(discs, key=lambda d: d.radius)
        knob_center = np.array(knob_part.center)
        
        # Find the red mark and white pointer using RGB data
        P = np.array(sc.P)
        rgb = np.array(sc.rgb)
        if len(P) == 0:
            return s.fail('perception')

        # Red mark: high R, low G and B
        mask_red = (rgb[:, 0] > 150) & (rgb[:, 1] < 110) & (rgb[:, 2] < 110)
        red_pts = P[mask_red][:, :2]
        if len(red_pts) < 5:
            return s.fail('perception')
        mark_center = np.mean(red_pts, axis=0)
        
        # White pointer: high R, G, and B
        mask_white = (rgb[:, 0] > 180) & (rgb[:, 1] > 180) & (rgb[:, 2] > 180)
        white_pts = P[mask_white][:, :2]
        if len(white_pts) < 5:
            return s.fail('perception')
        
        # The pointer nose is the white cluster closest to the knob's center
        dist_white_to_knob = np.linalg.norm(white_pts - knob_center, axis=1)
        idx_nearest_white = np.argmin(dist_white_to_knob)
        pointer_center = white_pts[idx_nearest_white]
        
        s.note(burner=burner.center, mark=mark_center, knob=knob_center, pointer=pointer_center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # The burner is 3mm tall. We place the pot on top of it.
        # Pot reference point is middle of underside.
        dest = place_on(burner, pot, gap=0.001)
        held_pot, why = pick_for(r, pot, dest)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        # Calculate rotation: from current pointer direction to target mark direction
        curr_az = math.atan2(pointer_center[1] - knob_center[1], pointer_center[0] - knob_center[0])
        target_az = math.atan2(mark_center[1] - knob_center[1], mark_center[0] - knob_center[0])
        delta_theta = wrap(target_az - curr_az)
        s.note(delta_theta=delta_theta)
        
        # Grasp the knob by its grip bar.
        # Bar height is approx 12-15mm above the base (which is 6mm).
        knob_grasp_z = knob_part.top + 0.012
        # The grip bar is along the pointer axis. To grasp across it, az = pointer_az + pi/2.
        grasp_az = curr_az + math.pi/2
        
        # The bar is thin (6-8mm). Use 0.01m for the grasp width.
        plan = plan_grasp(r, center=knob_center, width=0.01, top=knob_grasp_z, az=grasp_az)
        held_knob = grab(r, plan)
        if held_knob is None:
            return s.fail('grasp_miss')
        
        # Determine the initial TCP offset from the knob center
        p_start = r.tcp()
        v_start = np.array(p_start[:2]) - knob_center
        
        # Perform the turn in a series of small arc movements
        num_steps = 10
        for i in range(1, num_steps + 1):
            angle = delta_theta * (i / num_steps)
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            
            # Rotate the initial offset vector
            v_rot = np.array([
                v_start[0] * cos_a - v_start[1] * sin_a,
                v_start[0] * sin_a + v_start[1] * cos_a
            ])
            
            p_new = np.array([knob_center[0] + v_rot[0], knob_center[1] + v_rot[1], p_start[2]])
            # Keep the gripper tangential to the knob center
            new_az = math.atan2(v_rot[1], v_rot[0]) + math.pi/2
            r.move_line(p_new, topdown_R(new_az), T=0.5)
            
        let_go(r, held_knob)

    return None
