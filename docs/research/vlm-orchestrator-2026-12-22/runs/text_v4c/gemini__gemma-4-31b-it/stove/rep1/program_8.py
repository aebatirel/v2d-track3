from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Strategy:
    1. Use see(r) to find the pot (cup) and stove (tray or block).
    2. Process the point cloud on the stove top to find:
       - The burner (largest dark cluster).
       - The knob (smaller dark cluster).
       - The red mark (red points).
       - The knob pointer (white points).
    3. Pick the pot and place it on the burner.
    4. Grasp the knob and rotate it so the pointer points at the mark.
    """

    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        # The stove is low and long; it might be seen as a tray or a block
        stove = sc.find('tray')
        if stove is None:
            stove = sc.find('block')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        P = sc.P
        RGB = sc.rgb
        
        # Filter points on the stove surface (z near stove.top)
        # We use a small window around stove.top to capture the surface and features
        on_stove_mask = (np.abs(P[:, 2] - stove.top) < 0.01)
        P_stove = P[on_stove_mask]
        RGB_stove = RGB[on_stove_mask]
        
        if len(P_stove) < 20:
            return s.fail('perception')

        # Find the red mark: R is high, G and B are low
        red_mask = (RGB_stove[:, 0] > 120) & (RGB_stove[:, 1] < 100) & (RGB_stove[:, 2] < 100)
        red_pts = P_stove[red_mask]
        if len(red_pts) < 5:
            return s.fail('perception')
        mark_center = np.mean(red_pts, axis=0)[:2]
        
        # Find dark grey/black points (R, G, B all low)
        dark_mask = (RGB_stove[:, 0] < 90) & (RGB_stove[:, 1] < 90) & (RGB_stove[:, 2] < 90)
        dark_pts = P_stove[dark_mask]
        if len(dark_pts) < 20:
            return s.fail('perception')
            
        # Separate dark points into Burner and Knob clusters using distance
        c_all = np.mean(dark_pts, axis=0)
        dists_all = np.linalg.norm(dark_pts - c_all, axis=1)
        seed1 = dark_pts[np.argmax(dists_all)]
        dists_seed1 = np.linalg.norm(dark_pts - seed1, axis=1)
        seed2 = dark_pts[np.argmax(dists_seed1)]
        
        d1 = np.linalg.norm(dark_pts - seed1, axis=1)
        d2 = np.linalg.norm(dark_pts - seed2, axis=1)
        cluster1 = dark_pts[d1 < d2]
        cluster2 = dark_pts[d2 < d1]
        
        # Burner is the larger cluster; knob is the smaller one
        if len(cluster1) > len(cluster2):
            burner_pts, knob_pts = cluster1, cluster2
        else:
            burner_pts, knob_pts = cluster2, cluster1
            
        burner_center = np.mean(burner_pts, axis=0)[:2]
        knob_center = np.mean(knob_pts, axis=0)[:2]
        
        # Find the white pointer nose: R, G, B all high
        white_mask = (RGB_stove[:, 0] > 180) & (RGB_stove[:, 1] > 180) & (RGB_stove[:, 2] > 180)
        white_pts = P_stove[white_mask]
        
        if len(white_pts) < 5:
            # Fallback: Pointer is roughly towards the front edge (direction of base)
            # The base is at (0,0). Vector from knob to base is roughly OFF.
            pointer_dir = -knob_center / np.linalg.norm(knob_center)
        else:
            white_center = np.mean(white_pts, axis=0)[:2]
            pointer_dir = white_center - knob_center
            pointer_dir /= np.linalg.norm(pointer_dir)

        s.note(pot=pot.center, burner=burner_center, knob=knob_center, mark=mark_center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Burner is 3mm tall
        dest_pot = place_at(burner_center, z=stove.top + 0.003)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
            
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn knob to mark
    with step(r, 'turn_knob') as s:
        current_pointer_az = math.atan2(pointer_dir[1], pointer_dir[0])
        target_pointer_az = math.atan2(mark_center[1] - knob_center[1], mark_center[0] - knob_center[0])
        
        # Shortest rotation angle
        delta_theta = math.atan2(math.sin(target_pointer_az - current_pointer_az), 
                                 math.cos(target_pointer_az - current_pointer_az))
        
        # Grasp the knob: grip the bar at the side opposite to the pointer
        # Knob base radius is ~1.5cm; grip bar extends from center
        grasp_radius = 0.015 
        grasp_az = current_pointer_az + math.pi
        grasp_pos = knob_center + grasp_radius * np.array([math.cos(grasp_az), math.sin(grasp_az)])
        
        # The jaws should be separated along the azimuth perpendicular to the bar (the radial direction)
        # In plan_grasp, az is the diameter axis of the grasp.
        grasp_plan_az = current_pointer_az # Separated along the bar axis
        
        # Grip height: midway up the bar (base 6mm, bar total ~21mm)
        grip_z = stove.top + 0.015
        
        # Using a basic grasp for the knob
        grasp_plan = plan_grasp(r, center=grasp_pos, width=0.02, top=grip_z, az=grasp_plan_az)
        
        # Move to approach, grab, and rotate
        r.move_line(grasp_pos + np.array([0, 0, 0.03]), topdown_R(grasp_plan_az + math.pi/2), T=1.0)
        grab(r, grasp_plan)
        r.hold(0.2)
        
        # Rotate the knob in a smooth arc
        num_steps = 10
        for i in range(1, num_steps + 1):
            phi = current_pointer_az + (i / num_steps) * delta_theta
            curr_grasp_az = phi + math.pi
            p_curr = knob_center + grasp_radius * np.array([math.cos(curr_grasp_az), math.sin(curr_grasp_az)])
            # The tool orientation rotates with the knob
            r.move_line(p_curr + np.array([0, 0, 0]), topdown_R(phi + math.pi/2), T=0.4)
            
        r.open(0.05)
        r.home()

    return None
