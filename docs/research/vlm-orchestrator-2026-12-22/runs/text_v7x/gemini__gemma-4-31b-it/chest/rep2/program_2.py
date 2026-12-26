from lib7x import *
import numpy as np

def run(r, sk, **options):
    # 1. Perceive the initial scene
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None:
            return s.fail('perception')
        if cube is None:
            # Cube might be momentarily missed, we'll look again after opening the lid
            pass

    # 2. Open the lid
    # The lid is hinged at the back. The knob is 1cm from the front edge.
    # Depth vector (from front to back) should point away from the arm's base.
    depth_vec = lid.normal
    if np.dot(depth_vec, lid.center) < 0:
        depth_vec = -depth_vec
    
    # distance from knob center to hinge axis
    L = lid.width - 0.01
    # height of knob center above the hinge axis
    h = lid.knob.top - lid.top
    
    hinge_xy = lid.center + L * depth_vec
    hinge_z = lid.top
    p_hinge = np.r_[hinge_xy, hinge_z]
    
    # Knob path: P(theta) = P_hinge + L*cos(theta)*(-depth_vec) + (L*sin(theta) + h)*z_unit
    def get_knob_pos(theta):
        return p_hinge + L * np.cos(theta) * (-depth_vec) + np.r_[0, 0, L * np.sin(theta) + h]

    with step(r, 'open_lid') as s:
        # Grip the knob (a small ball)
        p_knob_start = get_knob_pos(0.0)
        phi = np.arctan2(p_knob_start[1], p_knob_start[0])
        # Azimuths square to the depth direction for the gripper
        az_options = [np.arctan2(depth_vec[1], depth_vec[0]) + np.pi/2, 
                      np.arctan2(depth_vec[1], depth_vec[0]) - np.pi/2]
        
        # Plan grasp for the ball
        plan = plan_grasp(r, p_knob_start[:2], 0.02, p_knob_start[2], z=p_knob_start[2], az=az_options, floor=p_knob_start[2] - 0.02)
        if not plan.ok:
            return s.fail('unreachable')
            
        # Pick the knob without lifting straight up (it's hinged)
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Swing open to ~110 degrees (1.92 radians)
        def open_motion(u):
            theta = 1.92 * u
            return get_knob_pos(theta), held.R()
            
        ok, worst = r.follow(lambda u: open_motion(u)[0], lambda u: open_motion(u)[1], T=4.0)
        if not ok:
            s.note(follow_failed=True)
            
        r.open(held.plan.gap_open)
        r.home()

    # 3. Put the cube into the chest
    with step(r, 'find_chest_and_cube') as s:
        sc = see(r)
        # The chest is likely seen as a tray once the lid is open
        chest = sc.find('tray')
        if chest is None:
            # fallback: find the block that isn't the cube
            chest = sc.find('block', exclude=[cube] if cube else [])
            if chest is None:
                return s.fail('perception')
        
        cube = sc.find('block', exclude=[chest])
        if cube is None:
            return s.fail('perception')

    with step(r, 'place_cube') as s:
        # Determine the destination inside the chest
        if chest.kind == 'tray':
            dest = place_in(chest, cube, floor=0.004)
        else:
            openings_list = openings(chest)
            if not openings_list:
                return s.fail('perception')
            opening = openings_list[0]
            dest = place_in_opening(chest, opening, cube)
            
        held, why = pick_for(r, cube, dest, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # When open, the lid might be seen as a 'board'. We track it by ID.
        lid_open = sc.get(lid.id)
        if lid_open is None:
            # If ID tracking failed, find a board of the same color near the chest
            lid_open = sc.find('board', color=lid.color)
            if lid_open is None:
                return s.fail('perception')
            
        # Use the pre-calculated arc to find the knob's current position
        p_knob_open = get_knob_pos(1.92)
        phi_open = np.arctan2(p_knob_open[1], p_knob_open[0])
        az_options = [np.arctan2(depth_vec[1], depth_vec[0]) + np.pi/2, 
                      np.arctan2(depth_vec[1], depth_vec[0]) - np.pi/2]
        
        # Grip the knob at the open position
        plan = plan_grasp(r, p_knob_open[:2], 0.02, p_knob_open[2], z=p_knob_open[2], az=az_options, floor=p_knob_open[2] - 0.02)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Swing the lid shut: theta from 1.92 back to 0
        def close_motion(u):
            theta = 1.92 * (1.0 - u)
            return get_knob_pos(theta), held.R()
            
        ok, worst = r.follow(lambda u: close_motion(u)[0], lambda u: close_motion(u)[1], T=4.0)
        
        r.open(held.plan.gap_open)
        r.home()

    return None
