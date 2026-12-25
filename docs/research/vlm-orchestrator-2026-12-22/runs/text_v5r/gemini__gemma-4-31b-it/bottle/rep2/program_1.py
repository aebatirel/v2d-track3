from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright on the coaster, neck up.
    
    Strategy:
    1. See the scene to identify the coaster, cube, and bottle.
    2. Move the cube off the coaster using place_aside.
    3. Identify the bottle's foot and neck by analyzing its point cloud.
    4. Grasp the bottle while it's lying on its side.
    5. Align the bottle's axis with the robot's arm plane.
    6. Reorient the bottle by 90 degrees so it stands upright with the foot down.
    7. Place the bottle on the coaster.
    """
    
    # --- Phase 1: Perception ---
    with step(r, 'look_initial') as s:
        sc = see(r)
        coaster = sc.find('disc')
        cube = sc.find('block', near=coaster)
        # The bottle is also a 'block'. Find the one that is NOT the cube.
        bottle = sc.find('block', exclude=[cube])
        
        if coaster is None or cube is None or bottle is None:
            return s.fail('perception')

    # --- Phase 2: Clear the Cube ---
    with step(r, 'clear_cube') as s:
        # Place the cube at a free spot 10cm away from the coaster
        dest_cube = place_aside(r, cube, 0.1, scene=sc)
        if dest_cube is None:
            return s.fail('unreachable')
            
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 3: Stand the Bottle ---
    with step(r, 'stand_bottle') as s:
        # Look again to refresh positions
        sc = see(r)
        bottle = sc.find('block', exclude=sc.find('block', near=dest_cube)) # avoid the cube we just moved
        coaster = sc.find('disc')
        if bottle is None or coaster is None:
            return s.fail('perception')

        # Determine the foot vs neck of the bottle.
        # The bottle is lying on its side. Its axis is long. 
        # The neck is narrower than the body.
        u = bottle.axis # long axis of the block
        P = bottle.P
        center = np.array(bottle.center)
        # Approximate 3D center of the lying bottle
        c3d = np.r_[center, bottle.top / 2]
        u3d = np.r_[u, 0]
        
        # Split points into two halves along the axis
        p_plus = [p for p in P if np.dot(p - c3d, u3d) > 0]
        p_minus = [p for p in P if np.dot(p - c3d, u3d) < 0]
        
        def get_avg_width(pts):
            if not pts: return float('inf')
            # Distance from point p to line (c3d, u3d)
            dists = [np.linalg.norm(np.cross(p - c3d, u3d)) for p in pts]
            return np.mean(dists)
            
        width_plus = get_avg_width(p_plus)
        width_minus = get_avg_width(p_minus)
        
        # The half with the smaller average width is the neck.
        # The foot is opposite to the neck.
        if width_plus < width_minus:
            foot_dir = -u
        else:
            foot_dir = u
            
        # Target place is the center of the coaster.
        # For a standing bottle, the reference point is the center of the foot.
        dest_bottle = place_at(coaster.center, z=coaster.top)
        
        # Pick the bottle while it's lying down.
        # We use a temporary place at its current position to get a stable lying grasp.
        pick_place = place_at(bottle.center, z=0)
        held_bottle, why = pick_for(r, bottle, pick_place)
        if held_bottle is None:
            return s.fail(why)
            
        # To use reorient effectively, we align the bottle's axis with the arm plane.
        # The arm plane is defined by the base and the current TCP.
        pos = held_bottle.where(r)
        az_tcp = math.atan2(pos[1], pos[0])
        
        # Turn the held bottle so its axis is aligned with the arm's azimuth.
        turn_to(held_bottle, 'axis', az_tcp)
        
        # Determine if the foot is pointing 'away' from the base or 'near' to it.
        arm_dir = np.array([math.cos(az_tcp), math.sin(az_tcp)])
        foot_dir_2d = foot_dir[:2]
        is_away = (np.dot(foot_dir_2d, arm_dir) > 0)
        
        # reorient(pi/2) pivots the hand such that the 'away' end of the part goes down.
        # If foot is away, pi/2 puts foot down. If foot is near, -pi/2 puts foot down.
        angle = math.pi / 2 if is_away else -math.pi / 2
        
        # Reorient to vertical. We pivot about the grip for simplicity.
        # Since the bottle was lying and we tilt by 90 deg, it will now be vertical.
        why = reorient(r, held_bottle, angle, pivot='grip')
        if why:
            return s.fail(why)
            
        # Put the bottle on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
