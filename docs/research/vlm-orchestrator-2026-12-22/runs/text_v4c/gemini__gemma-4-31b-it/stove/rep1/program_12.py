from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    """

    # --- 1. Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        
        # Stove is a flat slab, could be 'tray' or 'block'
        stove = sc.find('tray')
        if stove is None:
            stove = sc.find('block')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        # Burner is a black disc on the stove.
        burner = sc.find('disc')
        if burner is None:
            burner = sc.find('disc', near=stove.center)
            
        # Knob is a dark grey object. We exclude the stove.
        knob = sc.find('block', exclude=(stove,))
        if knob is None:
            knob = sc.find('block', near=stove.center)
            
        if burner is None or knob is None:
            return s.fail('perception')

        # Find the mark (red dot) and pointer (white nose) using the raw depth camera.
        rgb, P = r.look(VIEW)
        rgb = np.array(rgb)
        P = np.array(P)
        
        # Filter points on the stove surface to find the mark.
        stove_top = stove.top
        on_stove_mask = np.abs(P[:, 2] - stove_top) < 0.01
        S_rgb = rgb[on_stove_mask]
        S_P = P[on_stove_mask]
        
        if len(S_rgb) < 10:
            return s.fail('perception')

        # Red mark detection (Strong R, Low G, Low B)
        red_mask = (S_rgb[:, 0] > 140) & (S_rgb[:, 1] < 120) & (S_rgb[:, 2] < 120)
        mark_pts = S_P[red_mask]
        if len(mark_pts) < 5:
            # Try a more lenient mask if needed
            red_mask = (S_rgb[:, 0] > 120) & (S_rgb[:, 1] < 150) & (S_rgb[:, 2] < 150)
            mark_pts = S_P[red_mask]
            if len(mark_pts) < 5:
                return s.fail('perception')
        mark_center = np.mean(mark_pts, axis=0)[:2]
        
        # White pointer detection (High R, G, and B)
        white_mask = (S_rgb[:, 0] > 180) & (S_rgb[:, 1] > 180) & (S_rgb[:, 2] > 180)
        white_pts = S_P[white_mask]
        
        # The pointer is the white point closest to the knob's center.
        if len(white_pts) > 0:
            dists = np.linalg.norm(white_pts[:, :2] - knob.center, axis=1)
            pointer_pt = white_pts[np.argmin(dists)][:2]
            pointer_dir = pointer_pt - knob.center
            pointer_dir /= np.linalg.norm(pointer_dir)
        else:
            # Fallback: Pointer is likely pointing towards the front edge (approx -Y in stove frame)
            pointer_dir = np.array([0, -1])

        s.note(pot=pot.center, burner=burner.center, knob=knob.center, mark=mark_center)

    # --- 2. Place pot on burner ---
    with step(r, 'place_pot') as s:
        # Burner top is roughly 3mm above stove top.
        # place_at z is the reference point's height (bottom of pot).
        dest_pot = place_at(burner.center, z=stove.top + 0.003)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
            
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # --- 3. Turn knob to mark ---
    with step(r, 'turn_knob') as s:
        # Pointer direction in radians
        current_ptr_az = math.atan2(pointer_dir[1], pointer_dir[0])
        # Direction from knob center to mark
        target_ptr_az = math.atan2(mark_center[1] - knob.center[1], mark_center[0] - knob.center[0])
        
        # Shortest angular distance to rotate
        delta_theta = math.atan2(math.sin(target_ptr_az - current_ptr_az), 
                                 math.cos(target_ptr_az - current_ptr_az))
        
        # Grab the knob bar. The bar is aligned with the pointer.
        # Radius to grip the bar (base is ~3cm, bar extends slightly)
        radius = 0.018
        grasp_pos = knob.center + radius * pointer_dir
        # Jaws should be perpendicular to the pointer to grip the bar
        grasp_az = current_ptr_az + math.pi/2
        
        # Use the lower-level plan_grasp for the knob bar
        grip_z = stove.top + 0.012 # Middle of the 15mm grip bar
        grasp_plan = plan_grasp(r, center=grasp_pos, width=0.02, top=grip_z, az=grasp_az)
        
        # Approach and grab the knob
        r.move_line(grasp_pos + np.array([0, 0, 0.05]), topdown_R(grasp_az), T=1.0)
        r.move_line(grasp_plan.pose.p, grasp_plan.pose.R, T=0.5)
        grab(r, grasp_plan)
        r.hold(0.2)
        
        # Rotate the knob along a circular arc.
        # We break the rotation into steps to avoid singularities and maintain path.
        num_steps = 10
        for i in range(1, num_steps + 1):
            theta_curr = current_ptr_az + (i / num_steps) * delta_theta
            
            # Position on the arc
            pos_curr = knob.center + radius * np.array([math.cos(theta_curr), math.sin(theta_curr)])
            pos_curr = np.append(pos_curr, grasp_plan.pose.p[2])
            
            # Orientation: jaws stay perpendicular to the current pointer angle
            rot_curr = topdown_R(theta_curr + math.pi/2)
            
            r.move_line(pos_curr, rot_curr, T=0.5)
            
        r.open(0.05)
        r.home()

    return None

