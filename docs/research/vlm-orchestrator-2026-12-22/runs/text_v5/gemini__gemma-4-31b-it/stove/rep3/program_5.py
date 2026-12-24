from lib5 import *
import numpy as np
import math

class SimplePart:
    """A minimal object to mimic a Part for use with lib5 helpers if needed."""
    def __init__(self, xy, top, radius=0.02, kind='block'):
        self.center = np.array(xy)
        self.top = top
        self.radius = radius
        self.kind = kind
        self.id = "dummy"

def get_colored_points(rgb, P, stove_top, color_type):
    """Extract points based on color and height relative to the stove."""
    # Only look at points on or slightly above the stove top
    z_mask = (P[:, 2] >= stove_top - 0.005) & (P[:, 2] <= stove_top + 0.04)
    
    if color_type == 'black': # Burner
        # Low intensity in all channels
        c_mask = (rgb[:, 0] < 60) & (rgb[:, 1] < 60) & (rgb[:, 2] < 60)
    elif color_type == 'red': # Mark
        # High red, low green and blue
        c_mask = (rgb[:, 0] > 140) & (rgb[:, 1] < 110) & (rgb[:, 2] < 110)
    elif color_type == 'white': # Pointer
        # High intensity in all channels
        c_mask = (rgb[:, 0] > 180) & (rgb[:, 1] > 180) & (rgb[:, 2] > 180)
    elif color_type == 'grey': # Knob
        # Mid intensity, balanced channels
        c_mask = (rgb[:, 0] > 50) & (rgb[:, 0] < 160) & \
                 (rgb[:, 1] > 50) & (rgb[:, 1] < 160) & \
                 (rgb[:, 2] > 50) & (rgb[:, 2] < 160)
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
        # Stove is likely a block or tray
        stove = sc.find('tray')
        if stove is None:
            stove = sc.find('block')
            
        if pot is None or stove is None:
            return s.fail('perception: pot or stove not found')
            
        # Analyze raw look to find small features (burner, mark, knob)
        rgb, P_raw = r.look()
        P = drop_robot(r, P_raw)
        stove_top = stove.top
        
        burner_pts = get_colored_points(rgb, P, stove_top, 'black')
        mark_pts = get_colored_points(rgb, P, stove_top, 'red')
        knob_pts = get_colored_points(rgb, P, stove_top, 'grey')
        white_pts = get_colored_points(rgb, P, stove_top, 'white')
        
        if len(burner_pts) < 5 or len(mark_pts) < 5 or len(knob_pts) < 5:
            return s.fail('perception: features not found')
            
        burner_xy = np.mean(burner_pts[:, :2], axis=0)
        mark_xy = np.mean(mark_pts[:, :2], axis=0)
        knob_xy = np.mean(knob_pts[:, :2], axis=0)
        
        # Identify the pointer nose (the white point furthest from the knob center)
        if len(white_pts) > 5:
            dists = np.linalg.norm(white_pts[:, :2] - knob_xy, axis=1)
            nose_xy = white_pts[np.argmax(dists), :2]
        else:
            # Fallback: Use knob center and assume some orientation if white points are missing
            return s.fail('perception: pointer nose not found')

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Reference point for the pot is the center of the bottom
        # Burner is 3mm tall, so z = stove.top + 0.003
        dest_pot = place_at(burner_xy, z=stove_top + 0.003)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn the knob
    with step(r, 'turn_knob') as s:
        # Current angle of the pointer
        curr_angle = math.atan2(nose_xy[1] - knob_xy[1], nose_xy[0] - knob_xy[0])
        # Target angle of the mark
        target_angle = math.atan2(mark_xy[1] - knob_xy[1], mark_xy[0] - knob_xy[0])
        
        diff = target_angle - curr_angle
        # Normalize diff to [-pi, pi] to take the shorter path
        diff = (diff + math.pi) % (2 * math.pi) - math.pi
        
        if abs(diff) < 0.1:
            s.note("Knob already near target")
            return None

        # Grasp the knob: approach from above the grip bar
        # Knob height is approx 20mm total
        knob_z = stove_top + 0.02
        tcp_pos = np.r_[knob_xy, knob_z]
        
        r.move_line(tcp_pos + [0, 0, 0.04], topdown_R(0), T=1.0)
        r.open(0.05)
        r.move_line(tcp_pos, topdown_R(0), T=1.0)
        r.close()
        
        # The knob is a fixed object, so we move the TCP in an arc
        # Use the current distance from center to maintain the grasp
        v_start = r.tcp()[:2] - knob_xy
        r_dist = np.linalg.norm(v_start)
        theta_start = math.atan2(v_start[1], v_start[0])
        theta_end = theta_start + diff
        
        n_steps = 15
        for i in range(1, n_steps + 1):
            u = i / n_steps
            theta = theta_start + u * diff
            p_xy = knob_xy + r_dist * np.array([math.cos(theta), math.sin(theta)])
            r.move_line(np.r_[p_xy, knob_z], topdown_R(0), T=0.2)
        
        r.open(0.05)
        r.move_line(tcp_pos + [0, 0, 0.05], topdown_R(0), T=1.0)

    r.home()
    return None

