from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner of a toy stove and turn the knob to the red mark.
    
    The stove top is a flat slab. The burner is a black disc, the knob is a dark grey
    cylinder with a white pointer, and the mark is a red dot.
    """

    # 1. Perception Phase
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        
        # Stove is described as a slab; in see(r) it may be a 'tray' or 'block'
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if blocks:
                # The stove is the largest block (18-20cm wide)
                stove = max(blocks, key=lambda b: b.radius)

        if pot is None or stove is None:
            return s.fail('perception')

        # The burner, knob, and mark are small. Use RGB data to locate them.
        rgb, P = r.look()
        
        # Masks for identifying components based on typical toy colors
        red_mask = (rgb[:,0] > 140) & (rgb[:,1] < 110) & (rgb[:,2] < 110)
        black_mask = (rgb[:,0] < 100) & (rgb[:,1] < 100) & (rgb[:,2] < 100)
        white_mask = (rgb[:,0] > 180) & (rgb[:,1] > 180) & (rgb[:,2] > 180)

        # Filter points to be within the stove's general area
        # Stove radius is approx 10cm
        dist_to_stove = np.linalg.norm(P[:, :2] - np.array(stove.center), axis=1)
        stove_mask = dist_to_stove < 0.15

        red_pts = P[red_mask & stove_mask]
        black_pts = P[black_mask & stove_mask]
        white_pts = P[white_mask & stove_mask]

        if len(red_pts) < 5 or len(black_pts) < 10:
            return s.fail('perception')

        # Mark center (centroid of red points)
        mark_center = np.mean(red_pts[:, :2], axis=0)

        # Burner and Knob are both black.
        # The burner is a larger disc (radius 3-3.5cm), the knob is smaller.
        # We split black points into two clusters using a simple distance-based split.
        # Since they are on opposite sides of the middle line, we can use that.
        # The middle line is roughly perpendicular to the stove's axis.
        
        # Project black points onto stove axis to separate them
        # Stove axis is along the front edge.
        axis = np.array(stove.axis)
        projections = np.dot(black_pts[:, :2] - np.array(stove.center), axis)
        
        # Split by median projection to get the two sides
        median_proj = np.median(projections)
        side1 = black_pts[projections > median_proj]
        side2 = black_pts[projections <= median_proj]
        
        # One is the burner (larger disc), one is the knob (small cylinder)
        if len(side1) > len(side2) * 1.5:
            burner_pts, knob_pts = side1, side2
        elif len(side2) > len(side1) * 1.5:
            burner_pts, knob_pts = side2, side1
        else:
            # Fallback: Burner is typically further from the robot base than the knob
            d1 = np.linalg.norm(np.mean(side1[:, :2], axis=0))
            d2 = np.linalg.norm(np.mean(side2[:, :2], axis=0))
            if d1 > d2:
                burner_pts, knob_pts = side1, side2
            else:
                burner_pts, knob_pts = side2, side1

        burner_center = np.mean(burner_pts[:, :2], axis=0)
        knob_center = np.mean(knob_pts[:, :2], axis=0)

        # Pointer: white points nearest the knob center
        if len(white_pts) > 0:
            dists_to_knob = np.linalg.norm(white_pts[:, :2] - knob_center, axis=1)
            near_white = white_pts[dists_to_knob < 0.04]
            if len(near_white) > 0:
                pointer_center = np.mean(near_white[:, :2], axis=0)
            else:
                pointer_center = knob_center + 0.02 * np.array([1, 0]) # fallback
        else:
            pointer_center = knob_center + 0.02 * np.array([1, 0]) # fallback

        s.note(burner=burner_center, knob=knob_center, mark=mark_center, pointer=pointer_center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Burner is 3mm tall. The pot is a cup.
        burner_top = stove.top + 0.003
        dest = place_at(burner_center, z=burner_top)
        
        held_pot, why = pick_for(r, pot, dest)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        # Azimuth from knob center to current pointer position
        curr_az = math.atan2(pointer_center[1] - knob_center[1], pointer_center[0] - knob_center[0])
        # Azimuth from knob center to mark
        target_az = math.atan2(mark_center[1] - knob_center[1], mark_center[0] - knob_center[0])
        
        # Calculate required rotation
        delta_theta = wrap(target_az - curr_az)
        
        # Grasp the knob. The grip bar is aligned with the pointer.
        # Jaws should be square to the bar.
        grasp_az = curr_az + math.pi/2
        
        # Knob dimensions: base 6mm, bar 15mm. Total height ~ 21mm.
        knob_top = stove.top + 0.021
        # Base width is ~3cm. Use 0.03m as grasp width to be safe.
        plan = plan_grasp(r, center=knob_center, width=0.03, top=knob_top, z=stove.top, az=grasp_az)
        held_knob = grab(r, plan)
        if held_knob is None:
            return s.fail('grasp_miss')
        
        # Control loop for rotation
        # We use move_line in a series of small arcs to rotate the knob
        p_start = r.tcp()
        v_start = np.array(p_start[:2]) - knob_center
        z_tcp = p_start[2]
        
        num_steps = 12
        for i in range(1, num_steps + 1):
            angle = delta_theta * (i / num_steps)
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            
            # Rotate the offset vector
            v_rot = np.array([
                v_start[0] * cos_a - v_start[1] * sin_a,
                v_start[0] * sin_a + v_start[1] * cos_a
            ])
            
            p_new = np.array([knob_center[0] + v_rot[0], knob_center[1] + v_rot[1], z_tcp])
            # Update orientation to stay tangential to the knob center
            new_az = math.atan2(v_rot[1], v_rot[0]) + math.pi/2
            r.move_line(p_new, topdown_R(new_az), T=0.5)
            
        let_go(r, held_knob)

    return None
