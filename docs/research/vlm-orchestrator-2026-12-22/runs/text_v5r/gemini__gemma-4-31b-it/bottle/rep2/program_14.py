from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright on the coaster, neck up.
    
    Strategy:
    1. Perception: Find the coaster (could be a 'disc', 'lid', or the part the cube is on), 
       the cube (block on the coaster), and the bottle (the longest block).
    2. Clear Cube: Pick the cube and move it aside.
    3. Stand Bottle:
       - Identify the foot of the bottle (the wider end) using the points' spread.
       - Pick the bottle and carry it so its foot is positioned over the coaster's center.
       - Reorient the bottle to stand it upright by pivoting around the foot.
       - Lower it onto the coaster and release.
    """

    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Coaster can be classified as 'disc', 'lid', or a round 'block'.
        # The most reliable signal is that the cube is 'on' it.
        coaster = sc.find('disc')
        if coaster is None:
            coaster = sc.find('lid')
        
        # Find the cube first to see if it helps locate the coaster
        cube = sc.find('block', within=0.3) # look for any block
        if cube and cube.on:
            coaster = cube.on
        
        if coaster is None:
            # Fallback: look for a round block in the expected coaster region
            blocks = sc.all('block')
            for b in blocks:
                if b.box and b.box.shape == 'round' and b.length < 0.1:
                    coaster = b
                    break
        
        if coaster is None:
            return s.fail('perception')

        coaster_center = coaster.center
        coaster_top = coaster.top

        # Refine cube: the block nearest the coaster
        cube = sc.find('block', near=coaster_center, within=0.05)
        
        # Find the bottle: the longest block that isn't the cube
        blocks = sc.all('block')
        bottle = None
        if blocks:
            sorted_blocks = sorted(blocks, key=lambda b: b.length, reverse=True)
            for b in sorted_blocks:
                if b != cube:
                    bottle = b
                    break
        
        if cube is None or bottle is None:
            return s.fail('perception')

    # --- Phase 2: Clear the Cube ---
    with step(r, 'clear_cube') as s:
        dest_cube = place_aside(r, cube, 0.15, scene=sc)
        if dest_cube is None:
            return s.fail('unreachable')
            
        # Grasp high ('top') to ensure jaws are clear of the coaster
        held_cube, why = pick_for(r, cube, dest_cube, at='top')
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 3: Stand the Bottle ---
    with step(r, 'stand_bottle') as s:
        # Refresh perception
        sc = see(r)
        bottle = sc.get(bottle)
        if bottle is None:
            blocks = sc.all('block')
            if not blocks: return s.fail('perception')
            bottle = max(blocks, key=lambda b: b.length)

        # 1. Determine the foot of the bottle (the wider end)
        u_axis = bottle.axis
        center_xy = np.array(bottle.center)
        P = bottle.P
        
        # Split points into two halves along the bottle's axis
        p_plus = [p for p in P if np.dot(p[:2] - center_xy, u_axis) > 0]
        p_minus = [p for p in P if np.dot(p[:2] - center_xy, u_axis) < 0]
        
        def get_avg_radius(pts):
            if not pts: return 0.0
            # distance from point to axis line
            radii = [abs((p[0]-center_xy[0])*u_axis[1] - (p[1]-center_xy[1])*u_axis[0]) for p in pts]
            return np.mean(radii)
            
        # The neck is the end with the smaller average radius
        if get_avg_radius(p_plus) < get_avg_radius(p_minus):
            foot_dir = -u_axis # p_plus is neck, foot is opposite
        else:
            foot_dir = u_axis # p_minus is neck, foot is along u_axis
        
        # 2. Pick the bottle
        # We use a simple place_at to guide the initial pick
        held_bottle, why = pick_for(r, bottle, place_at(bottle.center))
        if held_bottle is None:
            return s.fail(why)
            
        # 3. Align and move foot to coaster center
        # Align the bottle's long axis with a fixed azimuth for predictability
        target_az = 0.0
        # Re-calculate current foot direction based on the grasp's alignment
        # pick_for usually aligns the 'axis' feature if requested; here we do it manually
        r.move_line(held_bottle.tcp_for(place_at(bottle.center), turn=target_az), 
                    topdown_R(target_az), T=2.0)
        
        # The bottle is now aligned with target_az (X-axis). 
        # Determine if the foot is at +X or -X relative to the center.
        # Since we manually moved it to target_az, and u_axis was the bottle's original axis:
        # If foot_dir == u_axis, then the foot is now at +X (if u_axis was aligned to target_az)
        # Actually, the simplest way is to check the dot product of foot_dir and the current axis.
        # For simplicity, let's assume we can just use the radial direction.
        
        # Move the bottle so the foot is exactly at coaster_center
        # Foot is distance (length/2) from center.
        # We align axis to target_az, then shift the whole bottle by (length/2) * foot_dir_current.
        u_current = np.array([math.cos(target_az), math.sin(target_az)])
        # We need to know if foot is +u_current or -u_current. 
        # To be safe, we'll use the initial u_axis and the turn applied.
        # But a better way: just use the known foot_dir and the robot's current orientation.
        # In our case, we forced target_az. If we assume u_axis was rotated to target_az:
        # if foot_dir is u_axis -> foot is at +u_current.
        is_foot_along_u = np.dot(foot_dir, u_axis) > 0
        foot_dir_current = u_current if is_foot_along_u else -u_current
        
        middle_target = np.array(coaster_center) + foot_dir_current * (bottle.length / 2.0)
        carry(r, held_bottle, place_at(middle_target), turn=target_az, height=0.1)
        
        # 4. Reorient to stand the bottle up
        # Pivot about the foot (now at coaster_center).
        # Angle: pi/2. The sign depends on if the foot is distal or proximal.
        # Distal: foot is further from base than center.
        is_distal = np.dot(foot_dir_current, radial(middle_target)) > 0
        angle = math.pi / 2 if is_distal else -math.pi / 2
        
        why = reorient(r, held_bottle, angle, 
                       pivot=np.r_[coaster_center, coaster_top], 
                       to=np.r_[coaster_center, coaster_top], 
                       keep_above=0.01)
        if why:
            return s.fail(why)
            
        # 5. Final placement
        lower(r, held_bottle, place_at(coaster_center), speed=0.01)
        let_go(r, held_bottle)

    return None

