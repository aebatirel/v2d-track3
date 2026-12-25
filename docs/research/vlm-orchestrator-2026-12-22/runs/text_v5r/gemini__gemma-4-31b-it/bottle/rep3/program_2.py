from lib5 import *
import numpy as np

def find_neck(bottle):
    """
    Analyzes the bottle's points to find which end is the narrower neck.
    Returns a unit vector along the bottle's axis pointing toward the neck.
    """
    pts = bottle.P
    center = bottle.center
    axis = bottle.axis
    # Project points onto the bottle's axis to separate the two ends
    mask = (pts[:, :2] - center) @ axis > 0
    pts1 = pts[mask]
    pts2 = pts[~mask]
    
    def get_avg_width(p):
        if len(p) == 0: return 1e6
        # Calculate the average distance of points from the long axis
        dists = np.linalg.norm(p[:, :2] - center - ((p[:, :2] - center) @ axis) * axis, axis=1)
        return np.mean(dists)
    
    if get_avg_width(pts1) < get_avg_width(pts2):
        return axis
    else:
        return -axis

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Stand the bottle upright (neck up) on the coaster.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        coaster = sc.find('disc')
        # There are typically two blocks: the cube on the coaster and the bottle lying down.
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
        
        # In case the bottle is identified as a cup (due to its shape)
        if bottle is None:
            bottle = sc.find('cup', exclude=[cube] if cube else [])
            
        if cube is None or bottle is None:
            return s.fail('perception')

    # Step 1: Remove the cube from the coaster
    with step(r, 'clear_cube') as s:
        # Move the cube to a free spot nearby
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
    with step(r, 'prepare_bottle') as s:
        # Find which end of the bottle is the neck
        v_neck = find_neck(bottle)
        s.note(v_neck=v_neck)
        
        # Define a target destination on the coaster, forcing the long axis to be radial (az=0)
        # This simplifies the rotation logic.
        bottle_dest = place_on(coaster, bottle, orient=('axis', 0.0))

    with step(r, 'pick_bottle') as s:
        # Pick the bottle for the destination (this chooses a suitable grasp)
        held, why = pick_for(r, bottle, bottle_dest)
        if held is None:
            return s.fail(why)

    with step(r, 'align_and_stand') as s:
        # Move the arm to the coaster's center with a top-down orientation at azimuth 0.
        # This aligns the bottle's long axis with the X-axis (the robot's radial plane).
        # p = (x, y, z), R = rotation, T = time
        r.move_line(np.r_[bottle_dest.xy, 0.1], topdown_R(0.0), T=2.0)
        
        # Determine if the neck is currently pointing away from or toward the base.
        # The bottle's current axis in world frame is rot(Z, -grasp_az) @ bottle.axis
        # but since we are at topdown_R(0), the gripper yaw is 0.
        # The bottle's vector in gripper frame:
        grasp_az = held.plan.az
        v_neck_gripper = np.dot(np.array([[np.cos(-grasp_az), -np.sin(-grasp_az)], 
                                         [np.sin(-grasp_az), np.cos(-grasp_az)]]), v_neck)
        
        # The current world-frame neck vector is rot(Z, 0) @ v_neck_gripper.
        # If v_neck_gripper[0] > 0, the neck points in +X (away from base).
        # a reorient(pi/2) tilts the part from horizontal to vertical.
        # Based on SO-101 geometry, tilting by pi/2 when the part axis is +X 
        # will move the +X end upward.
        if v_neck_gripper[0] > 0:
            angle = np.pi / 2
        else:
            angle = -np.pi / 2
            
        s.note(reorient_angle=angle)
        why = reorient(r, held, angle, pivot='grip')
        if why:
            return s.fail(why)

    with step(r, 'place_bottle') as s:
        # Now that the bottle is vertical (neck up), put it on the coaster.
        why = put(r, held, bottle_dest)
        if why:
            return s.fail(why)

    return None
