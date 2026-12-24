from lib5 import *
import numpy as np
import math

def get_colored_points(rgb, P, stove_top, color_type, center=None, radius=None):
    """Extract points based on color and height relative to the stove."""
    # Filter points by height (around the stove top)
    z_mask = (P[:, 2] >= stove_top - 0.005) & (P[:, 2] <= stove_top + 0.05)
    
    if color_type == 'black': # Burner
        # Low intensity in all channels
        c_mask = (rgb[:, 0] < 70) & (rgb[:, 1] < 70) & (rgb[:, 2] < 70)
    elif color_type == 'red': # Mark
        # High red, low green and blue
        c_mask = (rgb[:, 0] > 110) & (rgb[:, 1] < 110) & (rgb[:, 2] < 110)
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
        
    mask = z_mask & c_mask
    if center is not None and radius is not None:
        dist_sq = np.sum((P[:, :2] - center)**2, axis=1)
        mask = mask & (dist_sq < radius**2)
        
    pts = P[mask]
    return pts

def run(r, sk, **options):
    """
    Task: Put the pot on the burner of a toy stove and turn the knob to the red mark.
    """
    # 1. Perception phase
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception: no blocks found')
        
        # The stove is the largest block
        stove = max(blocks, key=lambda b: b.length * b.width)
        
        # The knob is a smaller block on the stove
        others = [b for b in blocks if b != stove]
        knob_part = None
        if others:
            knob_part = min(others, key=lambda b: b.length * b.width)
            
        if pot is None or stove is None or knob_part is None:
            return s.fail('perception: pot, stove or knob missing')
            
        # Analyze raw look for burner, mark, and pointer
        rgb, P_raw = r.look()
        P, _ = drop_robot(r, P_raw)
        stove_top = stove.top
        
        # Burner: search for black disc on stove top
        burner_pts = get_colored_points(rgb, P, stove_top, 'black')
        if len(burner_pts) < 10:
            return s.fail('perception: burner not found')
        burner_xy = np.mean(burner_pts[:, :2], axis=0)
        
        # Mark: search for red dot on stove top
        mark_pts = get_colored_points(rgb, P, stove_top, 'red')
        if len(mark_pts) < 5:
            return s.fail('perception: mark not found')
        mark_xy = np.mean(mark_pts[:, :2], axis=0)
        
        # Pointer: search for white points near the knob
        knob_xy = knob_part.center
        white_pts = get_colored_points(rgb, P, stove_top, 'white', center=knob_xy, radius=0.05)
        if len(white_pts) < 5:
            return s.fail('perception: pointer nose not found')
        # The nose is the white point furthest from the knob center
        dists = np.linalg.norm(white_pts[:, :2] - knob_xy, axis=1)
        nose_xy = white_pts[np.argmax(dists), :2]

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
        # Calculate the rotation needed
        curr_angle = math.atan2(nose_xy[1] - knob_xy[1], nose_xy[0] - knob_xy[0])
        target_angle = math.atan2(mark_xy[1] - knob_xy[1], mark_xy[0] - knob_xy[0])
        
        diff = target_angle - curr_angle
        diff = (diff + math.pi) % (2 * math.pi) - math.pi # Shortest path
        
        if abs(diff) < 0.05: # Already aligned
            return None

        # Grab the knob by its grip bar (approx 2-3 cm wide)
        # Knob height: base(6mm) + grip(12-15mm) ~ 20mm
        knob_top = stove_top + 0.02
        grasp_plan = plan_grasp(r, knob_xy, 0.025, knob_top, floor=stove_top)
        
        held_knob = grab(r, grasp_plan)
        if held_knob is None:
            return s.fail('grasp_miss: knob')

        # Move in an arc around the knob axis
        p0 = r.tcp()
        v0 = p0[:2] - knob_xy
        r_dist = np.linalg.norm(v0)
        theta0 = math.atan2(v0[1], v0[0])
        
        n_steps = 15
        for i in range(1, n_steps + 1):
            u = i / n_steps
            theta = theta0 + u * diff
            p_xy = knob_xy + r_dist * np.array([math.cos(theta), math.sin(theta)])
            # Maintain the same z and top-down orientation (using topdown_R)
            r.move_line(np.r_[p_xy, p0[2]], topdown_R(theta), T=0.15)
        
        # Release and retreat
        r.open(0.05)
        r.move_line(p0 + [0, 0, 0.05], topdown_R(0), T=0.5)

    r.home()
    return None

