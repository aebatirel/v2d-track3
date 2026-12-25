from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright on the coaster, neck up.
    
    Strategy:
    1. Perception: 
       - Coaster is likely a 'disc' or 'lid'.
       - Bottle is the longest 'block'.
       - Cube is the shortest 'block' (or the one remaining).
    2. Clear Cube: Pick the cube (at='mid') and move it aside.
    3. Stand Bottle:
       - Determine the foot of the bottle (the end with the larger radius).
       - Pick the bottle.
       - Position the bottle such that its foot is at the coaster center and the body 
         extends radially outward from the base.
       - Reorient (pivot around the foot) to lift the neck (distal end) upward.
       - Lower and release.
    """

    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The coaster is a flat round disc. It often classifies as 'disc' or 'lid'.
        coaster = sc.find('disc')
        if coaster is None:
            coaster = sc.find('lid')
        
        # Use blocks to find the bottle and cube
        blocks = sc.all('block')
        if len(blocks) < 2:
            # Try to find if the cube is 'on' something that is the coaster
            for b in blocks:
                if b.on:
                    coaster = b.on
                    break
        
        if coaster is None:
            # Last resort: look for a round-ish block
            for b in blocks:
                if b.box and b.box.shape == 'round':
                    coaster = b
                    break
        
        if coaster is None:
            return s.fail('perception')
        
        # Identify bottle (longest block) and cube (shortest block)
        if len(blocks) < 2:
            return s.fail('perception')
            
        sorted_blocks = sorted(blocks, key=lambda b: b.length)
        cube = sorted_blocks[0]
        bottle = sorted_blocks[-1]

    # --- Phase 2: Clear the Cube ---
    with step(r, 'clear_cube') as s:
        dest_cube = place_aside(r, cube, 0.15, scene=sc)
        if dest_cube is None:
            return s.fail('unreachable')
            
        # Using 'mid' is safer for cubes to avoid slips or collisions with the coaster
        held_cube, why = pick_for(r, cube, dest_cube, at='mid')
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 3: Stand the Bottle ---
    with step(r, 'stand_bottle') as s:
        # Refresh perception to update bottle position if it moved
        sc = see(r)
        bottle = sc.get(bottle)
        if bottle is None:
            blocks = sc.all('block')
            if not blocks: return s.fail('perception')
            bottle = max(blocks, key=lambda b: b.length)
        
        # 1. Determine the foot of the bottle
        # The foot is the wider end. We split the points along the bottle's axis.
        u_axis = bottle.axis
        center_xy = np.array(bottle.center)
        P = bottle.P
        
        p_plus = [p for p in P if np.dot(p[:2] - center_xy, u_axis) > 0]
        p_minus = [p for p in P if np.dot(p[:2] - center_xy, u_axis) < 0]
        
        def get_avg_radius(pts):
            if not pts: return 0.0
            # radius is distance from point to the axis line
            radii = [abs((p[0]-center_xy[0])*u_axis[1] - (p[1]-center_xy[1])*u_axis[0]) for p in pts]
            return np.mean(radii)
            
        # Foot is the end with the larger radius
        if get_avg_radius(p_plus) > get_avg_radius(p_minus):
            foot_dir = u_axis
        else:
            foot_dir = -u_axis
        
        # 2. Pick the bottle
        # We use a simple place_at to define the initial grasp
        held_bottle, why = pick_for(r, bottle, place_at(bottle.center))
        if held_bottle is None:
            return s.fail(why)
            
        # 3. Position the bottle for reorientation
        # We want the foot at coaster_center and the bottle axis aligned with the radial vector R.
        # To make the bottle extend radially outward, we want foot_dir = -R.
        R = radial(coaster_center)
        target_az = math.atan2(R[1], R[0])
        
        # The target center of the bottle is coaster_center + (length/2)*R
        # because if center is at center+L/2 and foot_dir is -R, the foot is at center.
        target_center = np.array(coaster_center) + (bottle.length / 2.0) * R
        
        # Carry the bottle to this center and align its axis with the radial direction
        carry(r, held_bottle, place_at(target_center), turn=target_az, height=0.1)
        
        # 4. Reorient to stand it up
        # Pivot around the foot (at coaster_center).
        # Since the neck is now at the distal end (target_center + L/2*R), 
        # a negative pitch angle (-pi/2) will lift the distal end upward.
        coaster_top = coaster.top
        pivot_pt = np.r_[coaster_center, coaster_top]
        
        why = reorient(r, held_bottle, -math.pi/2, 
                       pivot=pivot_pt, 
                       to=pivot_pt, 
                       keep_above=0.01)
        if why:
            return s.fail(why)
            
        # 5. Final descent and release
        # The bottle's foot is now at coaster_center; lower it to the surface.
        lower(r, held_bottle, place_at(coaster_center), speed=0.01)
        let_go(r, held_bottle)

    return None

