from lib7x import *
import numpy as np

def run(r, sk, **options):
    # Constants
    LID_OPEN_DEG = 110
    LID_OPEN_RAD = np.radians(LID_OPEN_DEG)
    
    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None:
            return s.fail('perception')
        if cube is None:
            # We will look for the cube again after opening the lid
            pass

    # Establish Lid Geometry
    # lid.center is the knob center.
    # The lid's long axis is lid.axis (width). The depth is across this axis (lid.normal).
    # The chest is in front of the robot, so the hinge (back) is away from the base.
    depth_vec_xy = lid.normal if np.dot(lid.normal, lid.center) > 0 else -lid.normal
    
    # The knob is approx 1cm from the front edge.
    # The lid's total depth is lid.width.
    # So the distance from knob to hinge is approx lid.width - 0.01m.
    # More accurately, we can estimate it from the provided scene description.
    dist_knob_to_hinge = lid.width - 0.01 
    
    hinge_xy = lid.center + dist_knob_to_hinge * depth_vec_xy
    p_hinge = np.r_[hinge_xy, lid.top]
    
    # Vector from hinge to knob when shut (theta=0)
    # v_shut is in the depth_vec direction, pointing towards the front.
    v_shut = -dist_knob_to_hinge * np.r_[depth_vec_xy, 0]
    # The knob is actually slightly higher than the hinge (lid top).
    # But we use p_hinge as the rotation center for the plate.
    # The knob center is at lid.knob.top - lid.knob.radius.
    # Let's just use the measured knob center relative to the hinge.
    p_knob_start = np.r_[lid.knob.center, lid.knob.top - lid.knob.radius]
    v_knob_rel_hinge = p_knob_start - p_hinge

    def get_knob_pos(theta):
        """Calculates knob center position for a given lid angle theta (0 = shut)."""
        # Rotation axis is the hinge line: parallel to lid.axis.
        # Rot axis unit vector:
        axis = np.r_[lid.axis, 0]
        # Rodrigues rotation formula: v_rot = v*cos(theta) + (axis x v)*sin(theta) + axis*(axis.v)*(1-cos(theta))
        v = v_knob_rel_hinge
        v_rot = v * np.cos(theta) + np.cross(axis, v) * np.sin(theta) + axis * np.dot(axis, v) * (1 - np.cos(theta))
        return p_hinge + v_rot

    # 2. Open the Lid
    with step(r, 'open_lid') as s:
        p_knob_start_xy = p_knob_start[:2]
        # Grasp azimuth: square to the depth vector
        az_base = np.arctan2(depth_vec_xy[1], depth_vec_xy[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # Ball diameter for grasp
        grasp_width = 2 * lid.knob.radius
        plan = plan_grasp(r, p_knob_start_xy, grasp_width, lid.knob.top, 
                          z=p_knob_start[2], az=az_options, floor=lid.top)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        def open_motion(u):
            theta = LID_OPEN_RAD * u
            return get_knob_pos(theta), held.R()
            
        # Slower motion to reduce track error
        ok, worst = r.follow(lambda u: open_motion(u)[0], lambda u: open_motion(u)[1], T=7.0)
        if not ok:
            s.note(follow_failed=True)
            
        r.open(held.plan.gap_open)
        r.home()

    # 3. Put the Cube into the Chest
    with step(r, 'find_cube_and_chest') as s:
        sc = see(r)
        # Chest should be a tray now.
        chest = sc.find('tray')
        if chest is None:
            # Robust fallback: search for a block near the original lid position
            blocks = sc.all('block')
            best_chest = None
            min_dist = 0.1
            for b in blocks:
                d = np.linalg.norm(b.center - lid.center)
                if d < min_dist:
                    min_dist = d
                    best_chest = b
            chest = best_chest
            
        # The cube is the other block
        cube = sc.find('block', exclude=[chest])
        if cube is None:
            return s.fail('perception')
        if chest is None:
            return s.fail('perception')

    with step(r, 'place_cube') as s:
        # Determine placement
        if chest.kind == 'tray':
            # Floor is 4mm according to task description
            dest = place_in(chest, cube, floor=0.004)
        else:
            # If seen as block, try to find an opening
            ops = openings(chest)
            if not ops:
                # Fallback to place_at the chest center
                dest = place_at(chest.center, z=0.004)
            else:
                dest = place_in_opening(chest, ops[0], cube)
            
        # Pick cube for destination
        held, why = pick_for(r, cube, dest, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # 4. Close the Lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the lid again (it might be seen as 'board' or 'block' now)
        lid_open = sc.get(lid.id)
        if lid_open is None:
            # search by color and proximity to chest
            lid_open = sc.find('board', color=lid.color, near=chest.center)
            if lid_open is None:
                lid_open = sc.find('block', color=lid.color, near=chest.center)
            if lid_open is None:
                return s.fail('perception')
        
        p_knob_open = get_knob_pos(LID_OPEN_RAD)
        az_base = np.arctan2(depth_vec_xy[1], depth_vec_xy[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        plan = plan_grasp(r, p_knob_open[:2], 2 * lid.knob.radius, lid.knob.top, 
                          z=p_knob_open[2], az=az_options, floor=lid.top)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        def close_motion(u):
            theta = LID_OPEN_RAD * (1.0 - u)
            return get_knob_pos(theta), held.R()
            
        ok, worst = r.follow(lambda u: close_motion(u)[0], lambda u: close_motion(u)[1], T=7.0)
        
        r.open(held.plan.gap_open)
        r.home()

    return None
