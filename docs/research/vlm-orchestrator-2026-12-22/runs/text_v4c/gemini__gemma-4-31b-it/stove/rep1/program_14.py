from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    - Burner: Black disc on the stove.
    - Knob: Dark grey cylinder with grip bar and white pointer.
    - Mark: Red dot on the stove.
    """

    # --- 1. Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        
        # Stove is usually seen as a 'tray' or 'block'
        stove = sc.find('tray')
        if stove is None:
            stove = sc.find('block')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        # Use see(r) to find the burner and knob as parts
        # Burner is a black disc
        burner = sc.find('disc')
        if burner is None:
            # Fallback: use a point near the stove center
            burner_center = np.array(stove.center)
        else:
            burner_center = np.array(burner.center)
        
        # Knob is likely a small block (not the stove)
        # We find the block nearest the stove front, but not the stove itself
        knob = None
        for p in sc.all('block'):
            if p == stove: continue
            if 0.04 < np.linalg.norm(np.array(p.center) - np.array(stove.center)) < 0.12:
                knob = p
                break
        
        if knob is None:
            # Fallback: search for any block that's not the stove
            knob = sc.find('block', exclude=(stove,))
            
        if knob is None:
            return s.fail('perception')
        
        knob_center = np.array(knob.center)
        
        # For the red mark and pointer, we need RGB data
        rgb, P = r.look(VIEW)
        rgb = np.array(rgb)
        P = np.array(P)
        
        # The previous crash happened because we tried to index the rgb image with a 
        # boolean mask from the filtered point cloud P. 
        # Instead, we find the red mark in the image and approximate its 3D position.
        # Since the stove is flat, we can use a simple linear approximation 
        # relative to the stove's known center.
        
        # 1.1 Find the red mark in the image
        red_mask = (rgb[:, :, 0] > 140) & (rgb[:, :, 1] < 120) & (rgb[:, :, 2] < 120)
        red_coords = np.argwhere(red_mask)
        if len(red_coords) < 5:
            # Try a more lenient mask
            red_mask = (rgb[:, :, 0] > 120) & (rgb[:, :, 1] < 140) & (rgb[:, :, 2] < 140)
            red_coords = np.argwhere(red_mask)
            if len(red_coords) < 5:
                # If we can't find the red mark, we fail perception
                return s.fail('perception')
        
        # Centroid of red pixels in image (y, x)
        mark_px = np.mean(red_coords, axis=0)
        
        # 1.2 Approximate the 3D position of the red mark
        # We use the knob and stove center to map image pixels to world coords
        # as a rough approximation.
        # Since the stove is flat and the camera is fixed, we can use the relative
        # offset from the stove center if we assume the stove center is the image center.
        # A better way: find the pixel of the stove center if possible.
        # For now, let's estimate mark_center based on the distance from the knob.
        # The mark is 10mm outside the knob base rim.
        # We can't accurately map pixels without intrinsics, but we can estimate
        # the direction from the knob center to the mark.
        
        # Estimate the image center
        img_center = np.array([rgb.shape[0]//2, rgb.shape[1]//2])
        # Direction from image center to red mark
        mark_dir_px = mark_px - img_center
        # We assume this correlates to the world direction
        mark_dir_world = np.array([mark_dir_px[1], -mark_dir_px[0]])
        mark_dir_world /= np.linalg.norm(mark_dir_world)
        
        # Mark center = knob_center + 0.035 * mark_dir_world (rim ~3cm + 1cm offset)
        mark_center = knob_center + 0.035 * mark_dir_world

        # 1.3 Find the white pointer on the knob
        # White mask: High R, G, and B
        white_mask = (rgb[:, :, 0] > 180) & (rgb[:, :, 1] > 180) & (rgb[:, :, 2] > 180)
        # Filter white pixels to be near the knob's image position
        # We don't know the knob's image position, but we can search the whole image
        # and find the cluster closest to the image center (where the stove is).
        white_coords = np.argwhere(white_mask)
        if len(white_coords) > 0:
            # Find white points closest to the knob (approximated by image center)
            dists = np.linalg.norm(white_coords - img_center, axis=1)
            # The pointer is the white point furthest from the knob's image center
            # within a small radius.
            best_idx = np.argmin(dists)
            pointer_px = white_coords[best_idx]
            pointer_dir_px = pointer_px - img_center
            pointer_dir_world = np.array([pointer_dir_px[1], -pointer_dir_px[0]])
            pointer_dir_world /= np.linalg.norm(pointer_dir_world)
        else:
            # Default pointer direction (OFF is towards arm)
            pointer_dir_world = np.array([0, -1])

        s.note(pot=pot.center, burner=burner_center, knob=knob_center, mark=mark_center)

    # --- 2. Place pot on burner ---
    with step(r, 'place_pot') as s:
        dest_pot = place_at(burner_center, z=stove.top + 0.003)
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # --- 3. Turn knob to mark ---
    with step(r, 'turn_knob') as s:
        current_ptr_az = math.atan2(pointer_dir_world[1], pointer_dir_world[0])
        target_ptr_az = math.atan2(mark_center[1] - knob_center[1], mark_center[0] - knob_center[0])
        
        delta_theta = math.atan2(math.sin(target_ptr_az - current_ptr_az), 
                                 math.cos(target_ptr_az - current_ptr_az))
        
        # Grip the knob bar
        radius = 0.025 
        grasp_pos = knob_center + radius * pointer_dir_world
        grasp_az = current_ptr_az + math.pi/2
        grip_z = stove.top + 0.012 
        
        grasp_plan = plan_grasp(r, center=grasp_pos, width=0.03, top=grip_z, az=grasp_az)
        
        # Approach and grab
        r.move_line(grasp_pos + np.array([0, 0, 0.05]), topdown_R(grasp_az), T=1.0)
        r.move_line(grasp_plan.pose.p, grasp_plan.pose.R, T=0.5)
        grab(r, grasp_plan)
        r.hold(0.2)
        
        # Rotate the knob in steps
        num_steps = 6
        for i in range(1, num_steps + 1):
            theta_curr = current_ptr_az + (i / num_steps) * delta_theta
            pos_curr = knob_center + radius * np.array([math.cos(theta_curr), math.sin(theta_curr)])
            pos_curr_3d = np.append(pos_curr, grasp_plan.pose.p[2])
            rot_curr = topdown_R(theta_curr + math.pi/2)
            r.move_line(pos_curr_3d, rot_curr, T=0.7)
            
        r.open(0.05)
        r.home()

    return None

ACTION: TEST
