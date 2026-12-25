from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright on the coaster, neck up.
    
    Strategy:
    1. Perception: 
       - Find the coaster (disc).
       - Find the cube (block on the coaster, or as part of a 'lid').
       - Find the bottle (longest block).
    2. Clear the Cube: 
       - Use place_aside, pick_for, and put to move the cube.
    3. Stand the Bottle:
       - Identify the bottle's foot (the wide end).
       - Pick the bottle and align it along the x-axis (azimuth 0).
       - Carry it over the coaster.
       - Reorient the bottle around its foot to stand it upright.
       - Lower and release.
    """

    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Identify the coaster and the cube
        # A cube on a coaster is often detected as a 'lid' (knob = cube, plate = coaster)
        lid = sc.find('lid')
        if lid:
            cube = lid
            coaster_center = lid.knob.center
            coaster_top = lid.knob.base_top
        else:
            coaster = sc.find('disc')
            if coaster:
                coaster_center = coaster.center
                coaster_top = coaster.top
                # Cube is the block nearest the coaster
                cube = sc.find('block', near=coaster_center, within=0.05)
            else:
                # Fallback: search for a round block as the coaster
                blocks = sc.all('block')
                coaster_found = None
                for b in blocks:
                    if b.box and b.box.shape == 'round' and b.length < 0.1:
                        coaster_found = b
                        break
                if coaster_found:
                    coaster_center = coaster_found.center
                    coaster_top = coaster_found.top
                    cube = sc.find('block', near=coaster_center, within=0.05, exclude=[coaster_found])
                else:
                    return s.fail('perception')

        # Identify the bottle (the longest block not being the cube)
        blocks = sc.all('block')
        bottle = None
        if blocks:
            # Sort by length descending
            sorted_blocks = sorted(blocks, key=lambda b: b.length, reverse=True)
            for b in sorted_blocks:
                if b != cube:
                    bottle = b
                    break
        
        if cube is None or bottle is None:
            return s.fail('perception')

    # --- Phase 2: Clear the Cube ---
    with step(r, 'clear_cube') as s:
        # Place the cube aside to clear the coaster
        dest_cube = place_aside(r, cube, 0.15, scene=sc)
        if dest_cube is None:
            return s.fail('unreachable')
            
        # For a 'lid' part, pick_for automatically grasps the knob (the cube)
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 3: Stand the Bottle ---
    with step(r, 'stand_bottle') as s:
        # Refresh perception to update bottle pose
        sc = see(r)
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception')
        
        # Find bottle again (longest block)
        bottle = max(blocks, key=lambda b: b.length)
        
        # 1. Determine the foot (the wider end of the bottle)
        u_axis = bottle.axis
        center_xy = np.array(bottle.center)
        P = bottle.P
        
        # Project points onto the axis to split into two halves
        p_plus = [p for p in P if np.dot(p[:2] - center_xy, u_axis) > 0]
        p_minus = [p for p in P if np.dot(p[:2] - center_xy, u_axis) < 0]
        
        def get_radius(pts):
            if not pts: return 0.0
            # Average distance of points from the axis
            return np.mean([np.linalg.norm(np.cross(p[:2] - center_xy, u_axis)) for p in pts])
            
        # The end with the larger radius is the body; the foot is the flat end of the body
        # foot_dir is the unit vector from bottle center towards the foot
        foot_dir = u_axis if get_radius(p_plus) > get_radius(p_minus) else -u_axis
        
        # 2. Pick and align the bottle
        # Target location for the foot is the center of the coaster
        dest_bottle = place_at(coaster_center, z=coaster_top)
        
        # align bottle axis along azimuth 0 (x-axis)
        held_bottle, why = pick_for(r, bottle, dest_bottle, orient=('axis', 0))
        if held_bottle is None:
            return s.fail(why)
            
        # Carry to coaster height
        carry(r, held_bottle, dest_bottle, turn=0, height=0.1)
        
        # 3. Calculate the current foot position
        # Foot direction relative to the original bottle.axis
        s_foot = np.dot(foot_dir, u_axis)
        
        # The robot aligned the axis to azimuth 0. Let's find the exact final orientation.
        initial_az = math.atan2(u_axis[1], u_axis[0])
        turn = held_bottle.plan.info['turn']
        final_az = initial_az + turn
        u_current = np.array([math.cos(final_az), math.sin(final_az)])
        
        # Current foot direction in world frame
        foot_dir_current = s_foot * u_current
        
        # World position of the foot while held
        pos_now = held_bottle.where(r)
        foot_pos = pos_now + foot_dir_current * (bottle.length / 2.0)
        
        # 4. Reorient to stand the bottle up
        # If foot is distal (+x), positive pitch (top towards base) tilts foot down.
        # Note: orient=('axis', 0) makes u_current close to [1, 0, 0] or [-1, 0, 0].
        # We pivot around the foot and move the foot to the coaster center.
        angle = math.pi / 2 if foot_dir_current[0] > 0 else -math.pi / 2
        
        # Refine angle if u_current was aligned to y-axis (unlikely with az=0)
        if abs(foot_dir_current[0]) < 0.1:
            angle = math.pi / 2 if foot_dir_current[1] > 0 else -math.pi / 2
            
        why = reorient(r, held_bottle, angle, 
                       pivot=foot_pos, 
                       to=np.r_[coaster_center, coaster_top], 
                       keep_above=0.01)
        if why:
            return s.fail(why)
            
        # 5. Final placement
        # Use lower to ensure precise vertical descent onto the coaster
        lower(r, held_bottle, dest_bottle, speed=0.01)
        let_go(r, held_bottle)

    return None

