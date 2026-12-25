from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright on the coaster, neck up.
    
    Strategy:
    1. Identify the coaster (disc or lid), the cube (block or knob), and the bottle (longest block).
    2. Clear the cube from the coaster and place it aside.
    3. Identify the bottle's foot and neck using the point cloud widths at the ends of its axis.
    4. Pick the bottle and align it radially with the robot base to enable a correct pitch.
    5. Use reorient to stand the bottle upright (neck up).
    6. Place the bottle on the coaster.
    """
    
    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The coaster is a flat round disc. 
        # If the cube is on it, the camera may see the pair as a 'lid' (cube = knob, coaster = plate).
        coaster_part = sc.find('disc')
        if coaster_part is None:
            coaster_part = sc.find('lid')
        
        # The bottle is the longest block lying on its side.
        blocks = sc.all('block')
        bottle = None
        if blocks:
            bottle = max(blocks, key=lambda b: b.length)
        
        # The cube is the part to remove from the coaster.
        cube_to_pick = None
        if coaster_part and coaster_part.kind == 'lid':
            # If identified as a 'lid', the lid identity represents the cube+coaster assembly;
            # pick_for on a 'lid' targets the knob (the cube).
            cube_to_pick = coaster_part
        elif blocks:
            # Otherwise, the cube is the block that isn't the bottle.
            others = [b for b in blocks if b != bottle]
            if others:
                cube_to_pick = others[0]
        
        if coaster_part is None or bottle is None or cube_to_pick is None:
            s.note(found_coaster=coaster_part is not None, 
                   found_bottle=bottle is not None, 
                   found_cube=cube_to_pick is not None)
            return s.fail('perception')

    # --- Phase 2: Clear the Cube ---
    with step(r, 'clear_cube') as s:
        # Move the cube away from the coaster.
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
        # Refresh scene to get accurate positions after clearing the cube.
        sc = see(r)
        coaster = sc.find('disc') or sc.find('lid')
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception')
        bottle = max(blocks, key=lambda b: b.length)
        
        if coaster is None or bottle is None:
            return s.fail('perception')

        # Identify Foot vs Neck using point cloud spread.
        # The bottle axis is the direction of its length.
        u = bottle.axis
        c_xy = np.array(bottle.center)
        P = bottle.P
        
        # Split points into two ends along the axis to compare widths.
        p_plus = [p for p in P if np.dot(p[:2] - c_xy, u) > 0]
        p_minus = [p for p in P if np.dot(p[:2] - c_xy, u) < 0]
        
        def get_width(pts):
            if not pts: return 1.0
            # Width is the average distance of points to the axis line.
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
        
        # Pick the bottle. We pick it for the target destination to ensure the grasp is reachable.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
            
        # Align the bottle radially with the robot base before pitching it upright.
        # Pitching (wrist rotation) only works for standing the part up if the axis is radial.
        pos = held_bottle.where(r)
        az_arm = math.atan2(pos[1], pos[0])
        
        # Use carry to rotate the robot and part to the target azimuth (matching the bottle's axis).
        # The bottle's axis azimuth is simply the direction it is lying in.
        az_bottle = math.atan2(bottle.axis[1], bottle.axis[0])
        carry(r, held_bottle, pos, turn=az_bottle)
        
        # Re-check the current arm azimuth after the turn.
        pos = held_bottle.where(r)
        az_arm = math.atan2(pos[1], pos[0])
        arm_vec = np.array([math.cos(az_arm), math.sin(az_arm)])
        
        # Determine if the foot is at the distal end (furthest from base).
        is_foot_distal = np.dot(foot_dir, arm_vec) > 0
        
        # In SO-101, reorient angle pi/2 (pointing away from base) tilts the distal end down.
        # To put the foot down:
        # If foot is distal, tilt the distal end down (angle = pi/2).
        # If foot is proximal, tilt the proximal end down (angle = -pi/2).
        angle = math.pi / 2 if is_foot_distal else -math.pi / 2
        
        # Stand the bottle upright.
        why = reorient(r, held_bottle, angle, pivot='grip')
        if why:
            return s.fail(why)
            
        # Place the upright bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

