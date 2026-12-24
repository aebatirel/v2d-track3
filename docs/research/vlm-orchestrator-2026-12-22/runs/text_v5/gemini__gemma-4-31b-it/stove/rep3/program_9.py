from lib5 import *
import numpy as np
import math

def get_colored_points(rgb, P, z_min, z_max, color_type):
    """Extract points based on color and height relative to the stove top."""
    z_mask = (P[:, 2] >= z_min) & (P[:, 2] <= z_max)
    if color_type == 'black':
        # Burner: Low intensity in all channels
        c_mask = (rgb[:, 0] < 100) & (rgb[:, 1] < 100) & (rgb[:, 2] < 100)
    elif color_type == 'red':
        # Mark: Red dominates
        c_mask = (rgb[:, 0] > 100) & (rgb[:, 0] > rgb[:, 1] * 1.4) & (rgb[:, 0] > rgb[:, 2] * 1.4)
    elif color_type == 'white':
        # Pointer: High intensity in all channels
        c_mask = (rgb[:, 0] > 150) & (rgb[:, 1] > 150) & (rgb[:, 2] > 150)
    else:
        c_mask = np.zeros(len(P), dtype=bool)
    return P[z_mask & c_mask]

def run(r, sk, **options):
    """
    Task: Put the pot on the burner of a toy stove and turn the knob to the red mark.
    """
    # 1. Perception phase
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        
        # Stove can be identified as a 'tray' or 'block'
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if blocks:
                stove = max(blocks, key=lambda b: b.length * b.width)
        
        if stove is None:
            return s.fail('perception: stove not found')
        
        if pot is None:
            return s.fail('perception: pot not found')
            
        # Analyze raw look for burner, mark, and knob
        rgb, P_raw = r.look()
        P, _ = drop_robot(r, P_raw)
        stove_top = stove.top
        
        # Burner: black disc on stove top
        burner_pts = get_colored_points(rgb, P, stove_top - 0.002, stove_top + 0.005, 'black')
        if len(burner_pts) < 20:
            return s.fail('perception: burner not found')
        burner_xy = np.mean(burner_pts[:, :2], axis=0)
        
        # Mark: red dot on stove top
        mark_pts = get_colored_points(rgb, P, stove_top - 0.002, stove_top + 0.01, 'red')
        if len(mark_pts) < 5:
            return s.fail('perception: mark not found')
        mark_xy = np.mean(mark_pts[:, :2], axis=0)
        
        # Knob: find points higher than stove top, but not the pot
        pot_mask = np.linalg.norm(P[:, :2] - pot.center, axis=1) > pot.radius * 1.2
        knob_candidates = P[pot_mask & (P[:, 2] > stove_top + 0.005) & (P[:, 2] < stove_top + 0.05)]
        if len(knob_candidates) < 20:
            return s.fail('perception: knob not found')
        knob_xy = np.mean(knob_candidates[:, :2], axis=0)
        
        # Pointer: white points near the knob
        white_pts = get_colored_points(rgb, P, stove_top, stove_top + 0.05, 'white')
        # Filter for points near the identified knob center
        knob_white_pts = white_pts[np.linalg.norm(white_pts[:, :2] - knob_xy, axis=1) < 0.04]
        if len(knob_white_pts) < 5:
            return s.fail('perception: pointer nose not found')
        
        # The pointer nose is the white point furthest from the knob axis
        dists = np.linalg.norm(knob_white_pts[:, :2] - knob_xy, axis=1)
        nose_xy = knob_white_pts[np.argmax(dists), :2]

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Burner is 3mm tall. Pot bottom goes on burner top.
        dest_pot = place_at(burner_xy, z=stove_top + 0.003)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn the knob
    with step(r, 'turn_knob') as s:
        # Calculate rotation angles
        curr_angle = math.atan2(nose_xy[1] - knob_xy[1], nose_xy[0] - knob_xy[0])
        target_angle = math.atan2(mark_xy[1] - knob_xy[1], mark_xy[0] - knob_xy[0])
        
        diff = target_angle - curr_angle
        diff = (diff + math.pi) % (2 * math.pi) - math.pi # Shortest path
        
        if abs(diff) < 0.05: # Already aligned
            return None

        # Grasp the knob base
        # Base radius ~1.5cm, Height ~6mm. Grip bar adds more height.
        knob_grasp_z = stove_top + 0.012
        # width 0.03 matches the knob base diameter (2.8-3.4 cm)
        grasp_plan = plan_grasp(r, knob_xy, 0.03, knob_grasp_z + 0.01, floor=stove_top)
        
        held_knob = grab(r, grasp_plan)
        if held_knob is None:
            return s.fail('grasp_miss: knob')

        # Arc movement around the knob axis
        p0 = r.tcp()
        v0 = p0[:2] - knob_xy
        r_dist = np.linalg.norm(v0)
        theta0 = math.atan2(v0[1], v0[0])
        
        n_steps = 25
        for i in range(1, n_steps + 1):
            u = i / n_steps
            theta = theta0 + u * diff
            p_xy = knob_xy + r_dist * np.array([math.cos(theta), math.sin(theta)])
            # Move in arc, aligning wrist to tangent
            r.move_line(np.r_[p_xy, p0[2]], topdown_R(theta), T=0.1)
        
        # Release and retreat
        r.open(0.05)
        r.move_line(p0 + [0, 0, 0.05], topdown_R(0), T=0.3)

    r.home()
    return None

