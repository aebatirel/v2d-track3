from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright on the coaster, neck up.
    
    Strategy:
    1. Identify the coaster (seen as 'disc' or 'lid' if cube is on it), the cube, and the bottle.
    2. If the cube+coaster is seen as a 'lid', the cube is the knob; picking the 'lid' picks the cube.
    3. Move the cube aside to clear the coaster.
    4. Find the bottle (the long block) and identify its foot vs neck using the point cloud.
    5. Pick the bottle mid-body.
    6. Align the bottle's axis with the arm's plane (towards the coaster).
    7. Reorient the bottle by 90 degrees so the foot points down.
    8. Place the bottle upright on the coaster.
    """
    
    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The coaster is a flat round disc. 
        # If the cube is on it, the camera often sees them as one 'lid' (cube=knob, coaster=plate).
        coaster_part = sc.find('disc')
        if coaster_part is None:
            coaster_part = sc.find('lid')
        
        # The bottle is a round body (block) lying on its side. 
        # It's the block with the longest length.
        blocks = sc.all('block')
        bottle = None
        cube = None
        
        if blocks:
            # The longest block is the bottle.
            bottle = max(blocks, key=lambda b: b.length)
            # The other block (if any) is likely the cube.
            others = [b for b in blocks if b != bottle]
            if others:
                cube = others[0]
        
        # If we saw a 'lid', the 'knob' is effectively the cube.
        if coaster_part and coaster_part.kind == 'lid':
            cube_to_pick = coaster_part
        elif cube:
            cube_to_pick = cube
        else:
            cube_to_pick = None

        if coaster_part is None or bottle is None or cube_to_pick is None:
            # Log what was found to help debug
            s.note(found_coaster=coaster_part is not None, 
                   found_bottle=bottle is not None, 
                   found_cube=cube_to_pick is not None)
            return s.fail('perception')

    # --- Phase 2: Clear the Cube ---
    with step(r, 'clear_cube') as s:
        # Place the cube 12cm away from the coaster.
        dest_cube = place_aside(r, cube_to_pick, 0.12, scene=sc)
        if dest_cube is None:
            return s.fail('unreachable')
            
        # pick_for on a 'lid' targets the knob (the cube).
        held_cube, why = pick_for(r, cube_to_pick, dest_cube)
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 3: Stand the Bottle ---
    with step(r, 'stand_bottle') as s:
        # Refresh scene to get updated positions after moving the cube.
        sc = see(r)
        bottle = sc.find('block', exclude=[sc.find('block', near=dest_cube) if 'dest_cube' in locals() else None])
        coaster = sc.find('disc') or sc.find('lid')
        if bottle is None or coaster is None:
            return s.fail('perception')

        # Identify Foot vs Neck.
        # Bottle axis is the long direction.
        u = bottle.axis
        c_xy = np.array(bottle.center)
        P = bottle.P
        
        # Split points into two halves along the axis to find the narrower end.
        p_plus = [p for p in P if np.dot(p[:2] - c_xy, u) > 0]
        p_minus = [p for p in P if np.dot(p[:2] - c_xy, u) < 0]
        
        def get_width(pts):
            if not pts: return 1.0
            # Average distance from points to the axis line.
            dists = [np.linalg.norm(np.cross(p[:2] - c_xy, u)) for p in pts]
            return np.mean(dists)
            
        # The neck is narrower than the body.
        if get_width(p_plus) < get_width(p_minus):
            foot_dir = -u
        else:
            foot_dir = u
            
        # target is the center of the coaster, at the height of its top.
        dest_bottle = place_at(coaster.center, z=coaster.top)
        
        # Pick the bottle while it is lying down.
        # Grasp mid-body.
        pick_place = place_at(bottle.center, z=0)
        held_bottle, why = pick_for(r, bottle, pick_place)
        if held_bottle is None:
            return s.fail(why)
            
        # Alignment:
        # 1. Align the bottle's axis with the arm's current azimuth (radial line).
        pos = held_bottle.where(r)
        az_arm = math.atan2(pos[1], pos[0])
        turn_to(held_bottle, 'axis', az_arm)
        
        # 2. Determine if the foot is pointing away from or towards the base.
        arm_vec = np.array([math.cos(az_arm), math.sin(az_arm)])
        # foot_dir is already a unit vector.
        is_foot_away = np.dot(foot_dir, arm_vec) > 0
        
        # reorient logic: 
        # pi/2: hand horizontal, pointing away from base. 
        # angle > 0: turns the part's top (the end furthest from the hand/base) towards the base.
        # If the foot is 'away', tilting the neck 'towards the base' (angle > 0) puts the foot down.
        # If the foot is 'near', tilting the neck 'away from the base' (angle < 0) puts the foot down.
        angle = math.pi / 2 if is_foot_away else -math.pi / 2
        
        # Perform the reorientation. Pivot about the grip to simply stand it up.
        why = reorient(r, held_bottle, angle, pivot='grip')
        if why:
            return s.fail(why)
            
        # Put the bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

