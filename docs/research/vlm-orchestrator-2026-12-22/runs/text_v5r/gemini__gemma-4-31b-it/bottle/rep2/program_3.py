from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright on the coaster, neck up.
    
    Strategy:
    1. Identify the coaster (disc or lid), the cube (knob or block), and the bottle (longest block).
    2. Clear the cube from the coaster.
    3. Analyze the bottle's point cloud to distinguish the neck from the foot.
    4. Pick the bottle mid-body, align its axis radially to the robot base.
    5. Use reorient to pitch the bottle upright such that the foot is down.
    6. Place the bottle on the coaster.
    """
    
    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The coaster is a flat round disc. 
        # If the cube is on it, it may be seen as a 'lid' (cube=knob, coaster=plate).
        coaster_part = sc.find('disc')
        if coaster_part is None:
            coaster_part = sc.find('lid')
        
        # The bottle is a round body (block) lying on its side.
        blocks = sc.all('block')
        bottle = None
        cube_block = None
        
        if blocks:
            # The bottle is the longest block.
            bottle = max(blocks, key=lambda b: b.length)
            others = [b for b in blocks if b != bottle]
            if others:
                # The other block is likely the cube.
                cube_block = others[0]
        
        # The part to remove from the coaster.
        if coaster_part and coaster_part.kind == 'lid':
            cube_to_pick = coaster_part
        elif cube_block:
            cube_to_pick = cube_block
        else:
            cube_to_pick = None

        if coaster_part is None or bottle is None or cube_to_pick is None:
            s.note(found_coaster=coaster_part is not None, 
                   found_bottle=bottle is not None, 
                   found_cube=cube_to_pick is not None)
            return s.fail('perception')

    # --- Phase 2: Clear the Cube ---
    with step(r, 'clear_cube') as s:
        dest_cube = place_aside(r, cube_to_pick, 0.15, scene=sc)
        if dest_cube is None:
            return s.fail('unreachable')
            
        held_cube, why = pick_for(r, cube_to_pick, dest_cube)
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 3: Stand the Bottle ---
    with step(r, 'stand_bottle') as s:
        # Refresh scene to get the coaster clearly.
        sc = see(r)
        coaster = sc.find('disc') or sc.find('lid')
        bottle = sc.find('block', exclude=[sc.find('block', near=dest_cube.xy if 'dest_cube' in locals() else None)])
        
        # If we lost the bottle or coaster in the refresh, try to fall back to initial find.
        if bottle is None or coaster is None:
            return s.fail('perception')

        # Identify Foot vs Neck using point cloud.
        u = bottle.axis
        c_xy = np.array(bottle.center)
        P = bottle.P
        
        # Split points into two halves along the axis.
        p_plus = [p for p in P if np.dot(p[:2] - c_xy, u) > 0]
        p_minus = [p for p in P if np.dot(p[:2] - c_xy, u) < 0]
        
        def get_width(pts):
            if not pts: return 1.0
            # Calculate average distance from points to the axis line.
            dists = [np.linalg.norm(np.cross(p[:2] - c_xy, u)) for p in pts]
            return np.mean(dists)
            
        # The neck is narrower than the body.
        if get_width(p_plus) < get_width(p_minus):
            neck_dir = u
        else:
            neck_dir = -u
        foot_dir = -neck_dir
            
        # Target is the center of the coaster.
        dest_bottle = place_at(coaster.center, z=coaster.top)
        
        # Pick the bottle while it is lying down.
        pick_place = place_at(bottle.center, z=0)
        held_bottle, why = pick_for(r, bottle, pick_place)
        if held_bottle is None:
            return s.fail(why)
            
        # 1. Align bottle axis with the arm's radial plane.
        pos = held_bottle.where(r)
        az_arm = math.atan2(pos[1], pos[0])
        turn_to(held_bottle, 'axis', az_arm)
        
        # 2. Determine orientation for reorient.
        # Radial vector from base to bottle.
        arm_vec = np.array([math.cos(az_arm), math.sin(az_arm)])
        # foot_dir is the unit vector pointing from neck to foot.
        is_foot_away = np.dot(foot_dir, arm_vec) > 0
        
        # Reorient Logic:
        # angle = pi/2 pitches the wrist such that the end of the part 
        # furthest from the base (the "top") tilts towards the base.
        # If the foot is pointing away (is_foot_away=True), it is the "top".
        # Tilting the foot towards the base (angle=pi/2) would put the neck down.
        # Therefore, if foot is away, we tilt the foot away from the base (angle=-pi/2).
        # If foot is near, the neck is the "top", so we tilt the neck towards the base (angle=pi/2).
        angle = -math.pi / 2 if is_foot_away else math.pi / 2
        
        # Stand the bottle up.
        why = reorient(r, held_bottle, angle, pivot='grip')
        if why:
            return s.fail(why)
            
        # Put the bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

