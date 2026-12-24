from lib5 import *
import numpy as np
import math

def get_colored_points(rgb, P, stove_top, color_type):
    """Extract points based on color and height relative to the stove."""
    # Only look at points on or slightly above the stove top
    # Stove top is around 12-16mm. Burner is 3mm. Knob is 21mm.
    z_mask = (P[:, 2] >= stove_top - 0.005) & (P[:, 2] <= stove_top + 0.04)
    
    if color_type == 'black': # Burner
        # Low intensity in all channels
        c_mask = (rgb[:, 0] < 70) & (rgb[:, 1] < 70) & (rgb[:, 2] < 70)
    elif color_type == 'red': # Mark
        # High red, low green and blue
        c_mask = (rgb[:, 0] > 120) & (rgb[:, 1] < 120) & (rgb[:, 2] < 120)
    elif color_type == 'white': # Pointer nose
        # High intensity in all channels
        c_mask = (rgb[:, 0] > 160) & (rgb[:, 1] > 160) & (rgb[:, 2] > 160)
    elif color_type == 'grey': # Knob base/grip
        # Balanced mid-range
        c_mask = (rgb[:, 0] > 40) & (rgb[:, 0] < 180) & \
                 (rgb[:, 1] > 40) & (rgb[:, 1] < 180) & \
                 (rgb[:, 2] > 40) & (rgb[:, 2] < 180)
    else:
        c_mask = np.zeros(len(P), dtype=bool)
        
    pts = P[z_mask & c_mask]
    return pts

def run(r, sk, **options):
    """
    Task: Put the pot on the burner of a toy stove and turn the knob to the red mark.
    """
    # 1. Perception phase
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        # Stove is usually seen as a 'block' or 'tray'
        stove = sc.find('tray')
        if stove is None:
            stove = sc.find('block')
            
        if pot is None or stove is None:
            return s.fail('perception: pot or stove not found')
            
        # Analyze raw look to find small features
        rgb, P_raw = r.look()
        P = drop_robot(r, P_raw)
        stove_top = stove.top
        
        burner_pts = get_colored_points(rgb, P, stove_top, 'black')
        mark_pts = get_colored_points(rgb, P, stove_top, 'red')
        knob_pts = get_colored_points(rgb, P, stove_top, 'grey')
        white_pts = get_colored_points(rgb, P, stove_top, 'white')
        
        if len(burner_pts) < 10 or len(mark_pts) < 5 or len(knob_pts) < 10:
            return s.fail('perception: features not found')
            
        burner_xy = np.mean(burner_pts[:, :2], axis=0)
        mark_xy = np.mean(mark_pts[:, :2], axis=0)
        knob_xy = np.mean(knob_pts[:, :2], axis=0)
        
        # The pointer nose is the white point furthest from the knob center
        if len(white_pts) > 5:
            dists = np.linalg.norm(white_pts[:, :2] - knob_xy, axis=1)
            nose_xy = white_pts[np.argmax(dists), :2]
        else:
            return s.fail('perception: pointer nose not found')

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Burner is 3mm tall. Reference point for cup is the underside.
        dest_pot = place_at(burner_xy, z=stove_top + 0.003)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn the knob
    with step(r, 'turn_knob') as s:
        # Calculate the rotation needed for the pointer nose to point at the mark
        curr_angle = math.atan2(nose_xy[1] - knob_xy[1], nose_xy[0] - knob_xy[0])
        target_angle = math.atan2(mark_xy[1] - knob_xy[1], mark_xy[0] - knob_xy[0])
        
        diff = target_angle - curr_angle
        diff = (diff + math.pi) % (2 * math.pi) - math.pi # Shorter path
        
        if abs(diff) < 0.05: # Already aligned
            return None

        # To grasp the knob, we use the low-level plan_grasp and grab
        # Knob height: base (6mm) + grip bar (12-15mm) approx 20mm
        knob_top = stove_top + 0.02
        # Grab across the grip bar (approx 2.5cm width)
        grasp_plan = plan_grasp(r, knob_xy, 0.025, knob_top, floor=stove_top)
        
        # Execute grab
        held_knob = grab(r, grasp_plan)
        if held_knob is None:
            return s.fail('grasp_miss: knob')

        # Move the knob in an arc
        # Current TCP offset from knob center
        p0 = r.tcp()
        v0 = p0[:2] - knob_xy
        r_dist = np.linalg.norm(v0)
        theta0 = math.atan2(v0[1], v0[0])
        theta1 = theta0 + diff
        
        # Move in steps to maintain arc
        n_steps = 12
        for i in range(1, n_steps + 1):
            u = i / n_steps
            theta = theta0 + u * diff
            p_xy = knob_xy + r_dist * np.array([math.cos(theta), math.sin(theta)])
            # Maintain the same z and orientation (top-down)
            r.move_line(np.r_[p_xy, p0[2]], topdown_R(theta), T=0.2)
        
        # Release and retreat
        r.open(0.05)
        r.move_line(p0 + [0, 0, 0.05], topdown_R(0), T=0.5)

    r.home()
    return None

