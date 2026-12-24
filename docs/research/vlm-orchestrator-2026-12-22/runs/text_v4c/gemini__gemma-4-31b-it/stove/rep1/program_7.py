from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Strategy:
    1. Identify pot (cup) and stove (tray) using see(r).
    2. Identify burner, knob, and mark by filtering sc.P and sc.rgb based on color
       (Burner: black, Mark: red, Knob: dark grey with a white pointer).
    3. Place pot on the burner.
    4. Grasp the knob and rotate it so the white pointer points to the red mark.
    """

    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        stove = sc.find('tray')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        # Filter points on the stove surface
        P = sc.P
        RGB = sc.rgb
        # Stove surface is at stove.top; we look at points slightly above or at it
        on_stove_mask = (P[:, 2] >= stove.top - 0.005)
        P_stove = P[on_stove_mask]
        RGB_stove = RGB[on_stove_mask]
        
        if len(P_stove) < 10:
            return s.fail('perception')

        # Find the red mark (Red > 150, G < 100, B < 100)
        red_mask = (RGB_stove[:, 0] > 150) & (RGB_stove[:, 1] < 100) & (RGB_stove[:, 2] < 100)
        red_pts = P_stove[red_mask]
        if len(red_pts) < 5:
            return s.fail('perception')
        mark_center = np.mean(red_pts, axis=0)[:2]
        
        # Find black/dark grey points (R, G, B all < 100)
        black_mask = (RGB_stove[:, 0] < 100) & (RGB_stove[:, 1] < 100) & (RGB_stove[:, 2] < 100)
        black_pts = P_stove[black_mask]
        if len(black_pts) < 20:
            return s.fail('perception')
            
        # Separate black points into Burner and Knob clusters
        # Find two points far apart to seed clusters
        c_all = np.mean(black_pts, axis=0)
        dists_all = np.linalg.norm(black_pts - c_all, axis=1)
        seed1 = black_pts[np.argmax(dists_all)]
        dists_seed1 = np.linalg.norm(black_pts - seed1, axis=1)
        seed2 = black_pts[np.argmax(dists_seed1)]
        
        d1 = np.linalg.norm(black_pts - seed1, axis=1)
        d2 = np.linalg.norm(black_pts - seed2, axis=1)
        cluster1 = black_pts[d1 < d2]
        cluster2 = black_pts[d2 < d1]
        
        # Burner is the larger cluster (radius 3cm vs knob 1.5cm)
        if len(cluster1) > len(cluster2):
            burner_pts, knob_pts = cluster1, cluster2
        else:
            burner_pts, knob_pts = cluster2, cluster1
            
        burner_center = np.mean(burner_pts, axis=0)[:2]
        knob_center = np.mean(knob_pts, axis=0)[:2]
        
        # Find the white pointer nose (R, G, B all > 200)
        white_mask = (RGB_stove[:, 0] > 200) & (RGB_stove[:, 1] > 200) & (RGB_stove[:, 2] > 200)
        white_pts = P_stove[white_mask]
        if len(white_pts) < 5:
            # Fallback: if white not seen, the pointer is roughly the direction 
            # from knob to stove's front (stove.normal facing arm)
            off_dir = stove.normal if np.dot(stove.normal, -np.array(stove.center)) > 0 else -stove.normal
            pointer_dir = off_dir
        else:
            # The pointer is the vector from knob center to the white nose
            white_center = np.mean(white_pts, axis=0)[:2]
            pointer_dir = white_center - knob_center
            pointer_dir /= np.linalg.norm(pointer_dir)

        s.note(pot=pot.center, burner=burner_center, knob=knob_center, mark=mark_center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Burner top is 3mm above stove top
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
        
        # Rotation needed
        delta_theta = math.atan2(math.sin(target_pointer_az - current_pointer_az), 
                                 math.cos(target_pointer_az - current_pointer_az))
        
        # Grasp the knob: grip the bar at the opposite end of the pointer
        # Bar radius is approx 1.4cm from center
        grasp_radius = 0.014
        grasp_az = current_pointer_az + math.pi
        grasp_pos = knob_center + grasp_radius * np.array([math.cos(grasp_az), math.sin(grasp_az)])
        
        # Tool azimuth is perpendicular to the bar
        tool_az = current_pointer_az + math.pi/2
        
        # Use low-level grab for the knob
        grasp_plan = plan_grasp(r, center=grasp_pos, width=0.015, top=stove.top + 0.02, az=tool_az)
        
        r.move_line(grasp_pos + [0, 0, 0.03], topdown_R(tool_az), T=1.0)
        grab(r, grasp_plan)
        r.hold(0.2)
        
        # Rotate the knob in an arc
        num_steps = 15
        for i in range(1, num_steps + 1):
            # Current angle of the pointer
            phi = current_pointer_az + (i / num_steps) * delta_theta
            # TCP is opposite to pointer
            curr_grasp_az = phi + math.pi
            p_curr = knob_center + grasp_radius * np.array([math.cos(curr_grasp_az), math.sin(curr_grasp_az)])
            # Tool orientation stays perpendicular to the radius
            r.move_line(p_curr, topdown_R(phi + math.pi/2), T=0.3)
            
        r.open(0.05)
        r.home()

    return None

ACTION: TEST
