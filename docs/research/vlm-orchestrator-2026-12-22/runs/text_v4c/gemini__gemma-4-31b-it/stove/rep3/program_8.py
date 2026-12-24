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
        
        # Pot is an open cylinder (identified as 'cup')
        pot = sc.find('cup')
        # Stove top is a slab (identified as 'tray' or 'block')
        stove = sc.find('tray') or sc.find('block')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        P_all = np.array(sc.P)
        rgb_all = np.array(sc.rgb)
        if len(P_all) == 0:
            return s.fail('perception')

        # --- Find Red Mark ---
        # Red: High R, low G and B
        mask_red = (rgb_all[:, 0] > 150) & (rgb_all[:, 1] < 120) & (rgb_all[:, 2] < 120)
        red_pts = P_all[mask_red][:, :2]
        if len(red_pts) < 5:
            return s.fail('perception')
        mark_center = np.mean(red_pts, axis=0)
        
        # --- Find Dark Objects (Burner and Knob) ---
        # Burner (Black) and Knob (Dark Grey) are darker than the stove.
        # We use a slightly more generous threshold for dark grey.
        mask_dark = (rgb_all[:, 0] < 130) & (rgb_all[:, 1] < 130) & (rgb_all[:, 2] < 130)
        dark_pts = P_all[mask_dark][:, :2]
        if len(dark_pts) < 20:
            return s.fail('perception')

        # Simple clustering for burner and knob (expected 2 clusters)
        # Seed clusters by the two points furthest apart
        p0 = dark_pts[0]
        dists_sq = np.sum((dark_pts - p0)**2, axis=1)
        seed1 = dark_pts[np.argmax(dists_sq)]
        dists_sq2 = np.sum((dark_pts - seed1)**2, axis=1)
        seed2 = dark_pts[np.argmax(dists_sq2)]
        
        # Assign points to nearest seed
        d1 = np.sum((dark_pts - seed1)**2, axis=1)
        d2 = np.sum((dark_pts - seed2)**2, axis=1)
        cluster1 = dark_pts[d1 < d2]
        cluster2 = dark_pts[d2 < d1]
        
        # Identify burner (larger radius ~3cm) and knob (smaller radius ~1.5cm)
        def get_radius(pts):
            if len(pts) < 5: return 0
            center = np.mean(pts, axis=0)
            return np.mean(np.linalg.norm(pts - center, axis=1))

        r1, r2 = get_radius(cluster1), get_radius(cluster2)
        if r1 > r2:
            burner_pts, knob_pts = cluster1, cluster2
        else:
            burner_pts, knob_pts = cluster2, cluster1
            
        burner_center = np.mean(burner_pts, axis=0)
        knob_center = np.mean(knob_pts, axis=0)
        
        # --- Find White Pointer ---
        # Pointer: High R, G, and B
        mask_white = (rgb_all[:, 0] > 180) & (rgb_all[:, 1] > 180) & (rgb_all[:, 2] > 180)
        white_pts = P_all[mask_white][:, :2]
        if len(white_pts) < 5:
            # If the stove is white, white_pts will be large; we filter by proximity to knob.
            # We can't fail yet, just look for the closest white point.
            pass
        
        # The pointer nose is the white cluster closest to the knob's center
        # If white_pts is empty, we can't find the pointer.
        if len(white_pts) == 0:
            return s.fail('perception')
            
        dist_white_to_knob = np.linalg.norm(white_pts - knob_center, axis=1)
        pointer_center = white_pts[np.argmin(dist_white_to_knob)]
        
        s.note(burner=burner_center, mark=mark_center, knob=knob_center, pointer=pointer_center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Burner is 3mm tall. We place the pot's underside on top of the burner.
        # Stove top is stove.top.
        dest = place_at(burner_center, z=stove.top + 0.003)
        held_pot, why = pick_for(r, pot, dest)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        # Current pointer azimuth relative to knob center
        curr_az = math.atan2(pointer_center[1] - knob_center[1], pointer_center[0] - knob_center[0])
        # Target mark azimuth relative to knob center
        target_az = math.atan2(mark_center[1] - knob_center[1], mark_center[0] - knob_center[0])
        delta_theta = wrap(target_az - curr_az)
        s.note(delta_theta=delta_theta)
        
        # Grasp the knob by its grip bar.
        # The bar is aligned with the pointer. To grasp the bar (thin sides), 
        # the gripper's jaws should be perpendicular to the bar's axis.
        grasp_az = curr_az + math.pi/2
        
        # The bar is on top of the 6mm base and is 12-15mm tall.
        # Top of the object (for plan_grasp) is base (6mm) + bar (15mm) = 21mm.
        knob_top_z = stove.top + 0.021
        
        # We use a small width (1cm) and plan_grasp to find a reachable grip.
        plan = plan_grasp(r, center=knob_center, width=0.01, top=knob_top_z, z=stove.top, az=grasp_az)
        held_knob = grab(r, plan)
        if held_knob is None:
            return s.fail('grasp_miss')
        
        # Current TCP position after the grab
        p_start = r.tcp()
        v_start = np.array(p_start[:2]) - knob_center
        z_tcp = p_start[2]
        
        # Move in an arc
        num_steps = 8
        for i in range(1, num_steps + 1):
            angle = delta_theta * (i / num_steps)
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            
            v_rot = np.array([
                v_start[0] * cos_a - v_start[1] * sin_a,
                v_start[0] * sin_a + v_start[1] * cos_a
            ])
            
            p_new = np.array([knob_center[0] + v_rot[0], knob_center[1] + v_rot[1], z_tcp])
            # The gripper orientation must remain tangential to the arc
            new_az = math.atan2(v_rot[1], v_rot[0]) + math.pi/2
            r.move_line(p_new, topdown_R(new_az), T=0.4)
            
        let_go(r, held_knob)

    return None

