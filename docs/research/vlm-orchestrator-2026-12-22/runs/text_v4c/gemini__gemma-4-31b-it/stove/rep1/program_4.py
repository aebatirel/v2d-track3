from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    """
    
    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        # The stove is a flat slab, likely categorized as a tray or block.
        stove = sc.find('tray') or sc.find('block')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        # Determine the surface height of the stove.
        # The stove is a slab with a flat top; the median z of its points is a robust surface height.
        z_vals = [p[2] for p in stove.P]
        z_surf = np.median(z_vals)
        
        # Find points above the surface to identify Burner, Knob, and Mark.
        # We use a small threshold above the median surface height.
        P_above = [p for p in stove.P if p[2] > z_surf + 0.004]
        if len(P_above) < 20:
            return s.fail('perception')
            
        # Simple distance-based clustering to separate the three features.
        clusters = []
        for p in P_above:
            found = False
            for c in clusters:
                if np.linalg.norm(np.array(p[:2]) - np.array(c[0][:2])) < 0.015:
                    c.append(p)
                    found = True
                    break
            if not found:
                clusters.append([p])
        
        if len(clusters) < 3:
            return s.fail('perception')
            
        # Identify clusters by size: Burner (largest), Knob (medium), Mark (smallest).
        clusters.sort(key=len, reverse=True)
        
        burner_pts = clusters[0]
        knob_pts = clusters[1]
        mark_pts = clusters[2]
        
        burner_center = np.mean(burner_pts, axis=0)[:2]
        knob_center = np.mean(knob_pts, axis=0)[:2]
        mark_center = np.mean(mark_pts, axis=0)[:2]
        
        s.note(pot=pot.center, burner=burner_center, knob=knob_center, mark=mark_center, z_surf=z_surf)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # The pot's reference point is its underside. 
        # Place it so it rests on the burner top (burner is 3mm tall).
        dest_pot = place_at(burner_center, z=z_surf + 0.003)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
            
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn knob to mark
    with step(r, 'turn_knob') as s:
        # target_az is the direction from the knob center to the red mark.
        target_vec = mark_center - knob_center
        target_az = math.atan2(target_vec[1], target_vec[0])
        
        # The pointer starts near the OFF direction (towards the stove's front edge).
        # The front edge is the side nearest the arm's base (origin).
        vec_to_base = -np.array(stove.center)
        az_off = math.atan2(vec_to_base[1], vec_to_base[0])
        
        # The knob has a grip bar perpendicular to the pointer.
        # To rotate the pointer from az_off to target_az, we grasp the bar 
        # at (az_off + pi/2) and move the TCP to (target_az + pi/2).
        
        R_grasp = 0.015  # Radius to grasp the bar (base is ~3cm across)
        z_grasp = z_surf + 0.015  # Middle of the grip bar height
        
        # Initial grasp position
        phi_start = az_off + math.pi/2
        tcp_start = (
            knob_center[0] + R_grasp * math.cos(phi_start),
            knob_center[1] + R_grasp * math.sin(phi_start),
            z_grasp
        )
        
        # Target position for the knob pointer
        phi_end = target_az + math.pi/2
        tcp_end = (
            knob_center[0] + R_grasp * math.cos(phi_end),
            knob_center[1] + R_grasp * math.sin(phi_end),
            z_grasp
        )
        
        # 1. Move to grasp position
        r.move_line(tcp_start, topdown_R(phi_start), T=2.0)
        r.close()
        r.hold(0.5)
        
        # 2. Rotate the knob. We use a few intermediate points to ensure a smooth arc.
        # We move from phi_start to phi_end.
        num_steps = 5
        for i in range(1, num_steps + 1):
            frac = i / num_steps
            phi_curr = phi_start + frac * (phi_end - phi_start)
            # Wrap angle to stay in range
            phi_curr = (phi_curr + math.pi) % (2 * math.pi) - math.pi
            
            p_curr = (
                knob_center[0] + R_grasp * math.cos(phi_curr),
                knob_center[1] + R_grasp * math.sin(phi_curr),
                z_grasp
            )
            r.move_line(p_curr, topdown_R(phi_curr), T=1.0)
            
        # 3. Release and home
        r.open()
        r.home()

    return None
