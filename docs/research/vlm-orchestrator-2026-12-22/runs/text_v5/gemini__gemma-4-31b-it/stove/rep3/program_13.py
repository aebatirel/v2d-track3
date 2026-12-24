from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner of a toy stove and turn the knob to the red mark.
    The burner, knob, and mark are often merged into the stove 'tray' by the library,
    so we use color-based detection on the raw image and point cloud.
    """
    # 1. Perception phase
    with step(r, 'perception') as s:
        r.home()
        sc = see(r)
        
        # Pot: open cylinder -> 'cup'
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception: pot not found')
        
        # Stove: usually a 'tray' or 'block'
        stove = sc.find('tray') or sc.find('block')
        if stove is None:
            return s.fail('perception: stove not found')
        
        # Extract points and RGB to find burner, knob, and mark by color
        rgb = sc.rgb
        P_all = sc.P_all
        
        # Align point cloud with image
        # P_all is usually (N, 3) where N = H*W
        h, w, _ = rgb.shape
        if P_all.shape[0] == h * w:
            points = P_all.reshape(h, w, 3)
        else:
            # If the library already provides P as (H, W, 3), use it
            points = P_all if P_all.ndim == 3 else None

        if points is None:
            return s.fail('perception: point cloud alignment failed')

        # Burner: Black disc (R, G, B all low)
        mask_burner = np.all(rgb < 60, axis=-1)
        burner_pts = points[mask_burner]
        if len(burner_pts) < 10:
            return s.fail('perception: burner not found by color')
        burner_xy = np.mean(burner_pts[:, :2], axis=0)
        burner_z = np.mean(burner_pts[:, 2])

        # Mark: Red dot (R high, G and B low)
        mask_mark = (rgb[:, :, 0] > 150) & (rgb[:, :, 1] < 100) & (rgb[:, :, 2] < 100)
        mark_pts = points[mask_mark]
        if len(mark_pts) < 10:
            return s.fail('perception: mark not found by color')
        mark_xy = np.mean(mark_pts[:, :2], axis=0)

        # Knob Pointer: White (R, G, B all high)
        mask_pointer = np.all(rgb > 200, axis=-1)
        pointer_pts = points[mask_pointer]
        if len(pointer_pts) < 10:
            return s.fail('perception: pointer not found by color')
        pointer_centroid = np.mean(pointer_pts[:, :2], axis=0)

        # Knob Base: Dark grey (exclude black burner)
        mask_base = np.all((rgb < 110) & (rgb > 30), axis=-1)
        base_pts = points[mask_base]
        if len(base_pts) < 10:
            return s.fail('perception: knob base not found by color')
        knob_xy = np.mean(base_pts[:, :2], axis=0)
        knob_top = np.max(base_pts[:, 2]) + 0.015 # approx height with grip bar

    # 2. Place the pot on the burner
    with step(r, 'place_pot') as s:
        # Use place_at because the burner isn't a separate Part object
        # The pot's underside goes to the burner's top
        dest_pot = place_at(burner_xy, z=burner_z)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the red mark
    with step(r, 'turn_knob') as s:
        # Calculate rotation: from current pointer dir to target mark dir
        pointer_dir = pointer_centroid - knob_xy
        pointer_dir /= (np.linalg.norm(pointer_dir) + 1e-6)
        
        target_dir = mark_xy - knob_xy
        target_dir /= (np.linalg.norm(target_dir) + 1e-6)
        
        curr_angle = math.atan2(pointer_dir[1], pointer_dir[0])
        target_angle = math.atan2(target_dir[1], target_dir[0])
        diff = target_angle - curr_angle
        diff = (diff + math.pi) % (2 * math.pi) - math.pi
        
        if abs(diff) < 0.05:
            return None

        # Grasp the knob manually since it's merged with the stove
        # Knob base is ~3cm across, height is ~3.4cm
        plan = plan_grasp(r, knob_xy, width=0.031, top=knob_top)
        held_knob = grab(r, plan)
        if held_knob is None:
            return s.fail('grasp_miss: knob')
            
        # Rotate the knob in an arc
        p_start = r.tcp()
        v_start = p_start[:2] - knob_xy
        r_dist = np.linalg.norm(v_start)
        theta_start = math.atan2(v_start[1], v_start[0])
        
        n_steps = 20
        for i in range(1, n_steps + 1):
            u = i / n_steps
            theta = theta_start + u * diff
            p_xy = knob_xy + r_dist * np.array([math.cos(theta), math.sin(theta)])
            # Keep wrist perpendicular to the radius for a clean turn
            r.move_line(np.r_[p_xy, p_start[2]], topdown_R(theta + math.pi/2), T=0.1)
        
        r.open(0.05)
        r.move_line(p_start + [0, 0, 0.05], topdown_R(0), T=0.3)

    r.home()
    return None
