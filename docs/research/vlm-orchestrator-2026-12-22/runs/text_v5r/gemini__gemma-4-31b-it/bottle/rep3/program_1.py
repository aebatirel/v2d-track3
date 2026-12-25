from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Stand the bottle upright (neck up) on the coaster.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        coaster = sc.find('disc')
        # There are two blocks (cube and bottle), one is on the coaster.
        all_blocks = sc.all('block')
        if not coaster or not all_blocks:
            return s.fail('perception')
        
        cube = None
        bottle = None
        for b in all_blocks:
            if b.on == coaster:
                cube = b
            else:
                bottle = b
        
        # If bottle was not found as a block, check if it's a cup (lying on its side)
        if bottle is None:
            bottle = sc.find('cup', exclude=[cube] if cube else [])
            
        if cube is None or bottle is None:
            return s.fail('perception')

    # Step 1: Remove the cube from the coaster
    with step(r, 'clear_cube') as s:
        # Place the cube aside
        cube_dest = place_aside(r, cube, dist=0.1)
        if cube_dest is None:
            return s.fail('unreachable')
        
        held_cube, why = pick_for(r, cube, cube_dest)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, cube_dest)
        if why:
            return s.fail(why)

    # Step 2: Stand the bottle on the coaster
    with step(r, 'bottle_orientation') as s:
        # Find the neck direction of the bottle (the narrower end)
        # Use the 2D projection of points and the long axis
        pts_2d = bottle.P[:, :2]
        center_2d = bottle.center
        axis_2d = bottle.axis
        
        # Split points into two halves along the axis
        half1 = [p for p in pts_2d if (p - center_2d) @ axis_2d > 0]
        half2 = [p for p in pts_2d if (p - center_2d) @ axis_2d < 0]
        
        def get_avg_width(points, center, axis):
            if not points: return float('inf')
            widths = [np.linalg.norm(p - center - ((p - center) @ axis) * axis) for p in points]
            return np.mean(widths)
        
        w1 = get_avg_width(half1, center_2d, axis_2d)
        w2 = get_avg_width(half2, center_2d, axis_2d)
        
        # The narrower end is the neck
        v_neck = axis_2d if w1 < w2 else -axis_2d
        s.note(v_neck=v_neck)

    with step(r, 'pick_bottle') as s:
        # Pick the bottle lying on the table
        # We pick it for a temporary location to gain control
        bottle_pick_dest = place_at(bottle.center)
        held, why = pick_for(r, bottle, bottle_pick_dest)
        if held is None:
            return s.fail(why)

    with step(r, 'stand_bottle') as s:
        # To stand the bottle up using reorient(pi/2), the bottle's neck direction
        # must be aligned with the robot's arm plane (radial direction).
        # We move the gripper to an azimuth that aligns v_neck with the base.
        az = np.arctan2(v_neck[1], v_neck[0])
        target_xy = np.array([0.2 * np.cos(az), 0.2 * np.sin(az)])
        
        # Move the arm to the alignment position
        r.move_line(np.r_[target_xy, 0.1], topdown_R(az))
        
        # Reorient by pi/2. Given the alignment, this will tilt the bottle
        # from horizontal to vertical with the neck pointing up.
        why = reorient(r, held, np.pi / 2, pivot='grip')
        if why:
            return s.fail(why)

    with step(r, 'place_bottle') as s:
        # Place the now-vertical bottle on the coaster
        # place_on will set the target height to coaster.top
        bottle_dest = place_on(coaster, bottle)
        why = put(r, held, bottle_dest)
        if why:
            return s.fail(why)

    return None

