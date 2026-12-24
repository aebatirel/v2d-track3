from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner of a toy stove and turn the knob to the red mark.
    
    1. Perceive pot, burner, stove, knob, mark, and pointer.
    2. Move pot to burner.
    3. Turn knob to the red mark.
    """

    # 1. Perception Phase
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        burner = sc.find('disc')
        
        # Stove: Largest part that isn't the pot or burner
        others = sc.all()
        stove = None
        for p in others:
            if p != pot and p != burner:
                if stove is None or p.radius > stove.radius:
                    stove = p
        
        if pot is None or burner is None or stove is None:
            return s.fail('perception')

        # Knob: a block on the stove
        knob = None
        for b in sc.all('block'):
            if b == stove: continue
            dist = np.linalg.norm(np.array(b.center) - np.array(stove.center))
            if dist < 0.15:
                knob = b
                break
        
        if knob is None:
            knob = sc.find('block', near=stove.center, exclude=(stove, pot, burner))
        
        if knob is None:
            return s.fail('perception')

        # Identify Red Mark and White Pointer using RGB and Point Cloud
        rgb, P_all = r.look()
        H, W, _ = rgb.shape
        
        # Red Mark detection
        red_mask = (rgb[:, :, 0] > 120) & (rgb[:, :, 1] < 120) & (rgb[:, :, 2] < 120)
        red_coords = np.where(red_mask)
        mark_center = None
        if len(red_coords[0]) > 0:
            mark_pts = []
            for v, u in zip(red_coords[0], red_coords[1]):
                idx = v * W + u
                if idx < len(P_all):
                    pt = P_all[idx]
                    if abs(pt[2] - stove.top) < 0.02:
                        mark_pts.append(pt[:2])
            if mark_pts:
                mark_center = np.mean(mark_pts, axis=0)
        
        # White Pointer detection (near the knob)
        white_mask = (rgb[:, :, 0] > 180) & (rgb[:, :, 1] > 180) & (rgb[:, :, 2] > 180)
        white_coords = np.where(white_mask)
        pointer_center = None
        if len(white_coords[0]) > 0:
            ptr_pts = []
            for v, u in zip(white_coords[0], white_coords[1]):
                idx = v * W + u
                if idx < len(P_all):
                    pt = P_all[idx]
                    if np.linalg.norm(pt[:2] - np.array(knob.center)) < 0.05:
                        ptr_pts.append(pt[:2])
            if ptr_pts:
                pointer_center = np.mean(ptr_pts, axis=0)

        if mark_center is None or pointer_center is None:
            # Fallbacks to avoid perception failure if colors are slightly off
            if mark_center is None:
                mark_center = np.array(knob.center) + 0.05 * np.array([1, 0])
            if pointer_center is None:
                pointer_center = np.array(knob.center) + 0.03 * np.array([1, 0])

        s.note(burner=burner.center, knob=knob.center, mark=mark_center, pointer=pointer_center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Place pot on top of the burner disc
        dest = place_on(burner, pot, gap=0.0)
        
        held_pot, why = pick_for(r, pot, dest)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        knob_xy = np.array(knob.center)
        
        # Calculate azimuths
        curr_az = math.atan2(pointer_center[1] - knob_xy[1], pointer_center[0] - knob_xy[0])
        target_az = math.atan2(mark_center[1] - knob_xy[1], mark_center[0] - knob_xy[0])
        delta_theta = wrap(target_az - curr_az)
        
        # Grasp the knob: Jaws perpendicular to the bar (pointer axis)
        grasp_az = curr_az + math.pi/2
        # Use a reasonable width for the grip bar/base
        plan = plan_grasp(r, center=knob_xy, width=0.035, top=knob.top, z=stove.top, az=grasp_az)
        held_knob = grab(r, plan)
        if held_knob is None:
            return s.fail('grasp_miss')
        
        # Rotate the knob using an arc of move_line
        p_start = r.tcp()
        v_start = np.array(p_start[:2]) - knob_xy
        z_tcp = p_start[2]
        
        num_steps = 8
        for i in range(1, num_steps + 1):
            angle = delta_theta * (i / num_steps)
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            
            # Rotate start vector
            v_rot = np.array([
                v_start[0] * cos_a - v_start[1] * sin_a,
                v_start[0] * sin_a + v_start[1] * cos_a
            ])
            
            p_new = np.array([knob_xy[0] + v_rot[0], knob_xy[1] + v_rot[1], z_tcp])
            # Keep the gripper tangential to the knob center
            new_az = math.atan2(v_rot[1], v_rot[0]) + math.pi/2
            r.move_line(p_new, topdown_R(new_az), T=0.4)
            
        let_go(r, held_knob)

    return None

