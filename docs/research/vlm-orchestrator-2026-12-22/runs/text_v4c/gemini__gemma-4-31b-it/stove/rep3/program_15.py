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
        # Pot is the open cylinder (cup)
        pot = sc.find('cup')
        
        # Stove: Identify as a 'tray' (as seen in test traces) or fallback to largest part
        stove = sc.find('tray')
        if stove is None:
            stove = sc.find('block')
        if stove is None:
            all_p = sc.all()
            stove = all_p[0] if all_p else None
        
        if pot is None or stove is None:
            return s.fail('perception')

        # Get image for color-based feature detection
        rgb, P_all = r.look()
        H, W, _ = rgb.shape

        def get_centroid_and_z(color_mask_fn):
            mask = color_mask_fn(rgb)
            coords = np.where(mask)
            pts = []
            for v, u in zip(coords[0], coords[1]):
                idx = v * W + u
                if idx < len(P_all):
                    pt = P_all[idx]
                    # Filter points by height to be on the stove surface
                    # stove.top is the rim; the surface is slightly below
                    if abs(pt[2] - stove.top) < 0.02:
                        pts.append(pt)
            if not pts: return None, None
            pts = np.array(pts)
            centroid = np.mean(pts, axis=0)
            return centroid[:2], centroid[2]

        # Red Mark: (R high, G low, B low)
        mark_xy, mark_z = get_centroid_and_z(lambda img: (img[..., 0] > 120) & (img[..., 1] < 100) & (img[..., 2] < 100))
        
        # White Pointer: (R high, G high, B high)
        ptr_xy, ptr_z = get_centroid_and_z(lambda img: (img[..., 0] > 180) & (img[..., 1] > 180) & (img[..., 2] > 180))
        
        # Burner: Black disc (R low, G low, B low)
        # Since both burner and knob are dark, the burner is the larger black region
        burner_xy, burner_z = get_centroid_and_z(lambda img: (img[..., 0] < 60) & (img[..., 1] < 60) & (img[..., 2] < 60))
        
        # Knob Center: Search for dark grey area near the white pointer
        # Pointer tip is at ptr_xy, knob center is a few cm away
        knob_xy, knob_z = None, None
        if ptr_xy is not None:
            # Find points that are dark grey (60-120) and within a small radius of the pointer
            mask_grey = (rgb[..., 0] > 40) & (rgb[..., 0] < 130) & (rgb[..., 1] > 40) & (rgb[..., 1] < 130)
            coords = np.where(mask_grey)
            knob_pts = []
            for v, u in zip(coords[0], coords[1]):
                idx = v * W + u
                if idx < len(P_all):
                    pt = P_all[idx]
                    dist = np.linalg.norm(pt[:2] - ptr_xy)
                    if dist < 0.04 and abs(pt[2] - stove.top) < 0.02:
                        knob_pts.append(pt)
            if knob_pts:
                knob_pts = np.array(knob_pts)
                centroid = np.mean(knob_pts, axis=0)
                knob_xy, knob_z = centroid[:2], centroid[2]

        # Robustness check: if a feature is missing, use the stove center as a very rough fallback
        if burner_xy is None: burner_xy = np.array(stove.center); burner_z = stove.top
        if mark_xy is None: mark_xy = np.array(stove.center) + 0.05
        if ptr_xy is None: ptr_xy = np.array(stove.center) - 0.05
        if knob_xy is None: knob_xy = np.array(stove.center) - 0.03

        s.note(burner=burner_xy, mark=mark_xy, pointer=ptr_xy, knob=knob_xy)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Reference point of the pot is the underside center.
        # Place it exactly at the burner's top height.
        dest = place_at(burner_xy, z=burner_z)
        
        held_pot, why = pick_for(r, pot, dest)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        # Azimuth of the pointer relative to knob center
        curr_az = math.atan2(ptr_xy[1] - knob_xy[1], ptr_xy[0] - knob_xy[0])
        # Target azimuth of the mark relative to knob center
        target_az = math.atan2(mark_xy[1] - knob_xy[1], mark_xy[0] - knob_xy[0])
        delta_theta = wrap(target_az - curr_az)
        
        # Grasp the knob: the grip bar is aligned with the pointer.
        # Jaws should be perpendicular to the bar.
        grasp_az = curr_az + math.pi/2
        # Knob base diameter is ~3cm, grip bar is ~2.5cm. Use 3.5cm width.
        plan = plan_grasp(r, center=knob_xy, width=0.035, top=stove.top + 0.02, z=stove.top, az=grasp_az)
        held_knob = grab(r, plan)
        if held_knob is None:
            return s.fail('grasp_miss')
        
        # Rotate the knob
        p_start = r.tcp()
        v_start = np.array(p_start[:2]) - knob_xy
        z_tcp = p_start[2]
        
        # Perform rotation in small steps to avoid singularity or collisions
        num_steps = 10
        for i in range(1, num_steps + 1):
            angle = delta_theta * (i / num_steps)
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            
            v_rot = np.array([
                v_start[0] * cos_a - v_start[1] * sin_a,
                v_start[0] * sin_a + v_start[1] * cos_a
            ])
            
            p_new = np.array([knob_xy[0] + v_rot[0], knob_xy[1] + v_rot[1], z_tcp])
            # Gripper stays tangential to the rotation center
            new_az = math.atan2(v_rot[1], v_rot[0]) + math.pi/2
            r.move_line(p_new, topdown_R(new_az), T=0.3)
            
        let_go(r, held_knob)

    return None

ACTION: TEST
