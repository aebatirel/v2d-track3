from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner of a toy stove and turn the knob to the red mark.
    The burner and mark are too small/flat to be separate Parts, so we use the raw
    RGB and P (point cloud) from r.look() to locate them.
    """
    
    # 1. Perception Phase
    with step(r, 'perception') as s:
        r.home()
        # Use the lower-level look to get the dense point cloud aligned with RGB
        rgb, P = r.look() 
        # see(r) for typed parts like the pot and stove
        sc = see(r)
        
        # Find the pot (open cylinder)
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception: pot not found')
        
        # Find the stove (slab)
        stove = sc.find('tray') or sc.find('block')
        if stove is None:
            return s.fail('perception: stove not found')

        # To map pixels to 3D, we assume P[i, j] corresponds to rgb[i, j]
        # Burner: Black disc (R, G, B all low)
        mask_burner = np.all(rgb < 60, axis=-1)
        burner_pts = P[mask_burner]
        if len(burner_pts) < 10:
            return s.fail('perception: burner not found')
        burner_xy = np.mean(burner_pts[:, :2], axis=0)
        burner_z = np.mean(burner_pts[:, 2])
        
        # Mark: Red dot (R high, G and B low)
        mask_mark = (rgb[:, :, 0] > 150) & (rgb[:, :, 1] < 100) & (rgb[:, :, 2] < 100)
        mark_pts = P[mask_mark]
        if len(mark_pts) < 10:
            return s.fail('perception: mark not found')
        mark_xy = np.mean(mark_pts[:, :2], axis=0)
        
        # Knob: Look for the protrusion on the stove
        # The stove must be a block with a box for protrusions()
        if stove.kind != 'block' or stove.box is None:
            # Fallback: look for the grey base of the knob in RGB
            mask_base = np.all((rgb < 120) & (rgb > 40), axis=-1) & ~mask_burner
            base_pts = P[mask_base]
            if len(base_pts) < 10:
                return s.fail('perception: knob base not found')
            knob_xy = np.mean(base_pts[:, :2], axis=0)
        else:
            prots = protrusions(stove)
            if not prots:
                return s.fail('perception: knob protrusion not found')
            # The knob is on the other side of the middle line from the burner
            # Usually the only significant protrusion.
            knob_xy = prots[0].center

        # Pointer nose: White points (R, G, B all high) near the knob
        mask_white = np.all(rgb > 200, axis=-1)
        white_pts = P[mask_white]
        if len(white_pts) < 5:
            return s.fail('perception: pointer nose not found')
        
        # Find the white point closest to the knob axis
        dists = np.linalg.norm(white_pts[:, :2] - knob_xy, axis=1)
        nose_xy = white_pts[np.argmin(dists), :2]
        
        # Knob height for grasping
        knob_top = 0.015 + stove.top # approx base height + grip bar

    # 2. Place the pot on the burner
    with step(r, 'place_pot') as s:
        # reference point of pot is middle of underside
        dest_pot = place_at(burner_xy, z=burner_z)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the red mark
    with step(r, 'turn_knob') as s:
        # Current pointer direction
        pointer_dir = nose_xy - knob_xy
        curr_angle = math.atan2(pointer_dir[1], pointer_dir[0])
        
        # Target mark direction
        target_dir = mark_xy - knob_xy
        target_angle = math.atan2(target_dir[1], target_dir[0])
        
        # Shortest rotation
        diff = target_angle - curr_angle
        diff = (diff + math.pi) % (2 * math.pi) - math.pi
        
        if abs(diff) < 0.05:
            s.note("knob already aligned")
            return None

        # Grasp the knob. Width is roughly 3cm.
        plan = plan_grasp(r, knob_xy, width=0.032, top=knob_top)
        held_knob = grab(r, plan)
        if held_knob is None:
            return s.fail('grasp_miss: knob')
            
        # Determine the current TCP position and its radius from the knob center
        p_start = r.tcp()
        v_start = p_start[:2] - knob_xy
        r_dist = np.linalg.norm(v_start)
        theta_start = math.atan2(v_start[1], v_start[0])
        
        # Move the knob in an arc
        n_steps = 15
        for i in range(1, n_steps + 1):
            u = i / n_steps
            theta = theta_start + u * diff
            p_xy = knob_xy + r_dist * np.array([math.cos(theta), math.sin(theta)])
            # Keep the wrist oriented to move the knob comfortably
            # topdown_R creates a rotation matrix for a given azimuth
            r.move_line(np.r_[p_xy, p_start[2]], topdown_R(theta + math.pi/2), T=0.2)
        
        r.open(0.05)
        r.move_line(p_start + [0, 0, 0.05], topdown_R(0), T=0.3)

    r.home()
    return None

