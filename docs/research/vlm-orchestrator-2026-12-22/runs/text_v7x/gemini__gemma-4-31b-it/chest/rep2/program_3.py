from lib7x import *
import numpy as np

def run(r, sk, **options):
    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None:
            return s.fail('perception')
        # The cube is expected, but we'll look for it specifically in the placement phase

    # Geometry setup for the lid
    # The lid.normal is a unit xy vector across the long axis (width), so it's the depth direction.
    # We want depth_vec to point from front to back (away from the robot).
    depth_vec_xy = lid.normal
    if np.dot(depth_vec_xy, lid.center) < 0:
        depth_vec_xy = -depth_vec_xy
    
    depth_vec_3d = np.r_[depth_vec_xy, 0.0]
    
    # lid.width is the depth of the chest (the shorter dimension of the lid)
    # Knob is 1cm from the front edge. Distance from knob to hinge axis L:
    L = lid.width - 0.01
    # Knob center height h above the lid surface:
    h = lid.knob.top - lid.top
    
    # Hinge is at the back edge of the lid
    hinge_xy = lid.center + (lid.width / 2.0) * depth_vec_xy
    p_hinge = np.r_[hinge_xy, lid.top]
    
    def get_knob_pos(theta):
        # theta = 0 is shut. P_knob = P_hinge - L*cos(theta)*depth_vec + (L*sin(theta) + h)*z_unit
        return p_hinge - L * np.cos(theta) * depth_vec_3d + np.r_[0, 0, L * np.sin(theta) + h]

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        p_knob_start = get_knob_pos(0.0)
        # Grasp azimuths: square to the depth vector
        az_options = [np.arctan2(depth_vec_xy[1], depth_vec_xy[0]) + np.pi/2, 
                      np.arctan2(depth_vec_xy[1], depth_vec_xy[0]) - np.pi/2]
        
        # Plan a grasp for the ball knob. It's about 15-18mm across.
        plan = plan_grasp(r, p_knob_start[:2], 0.018, p_knob_start[2], 
                          z=p_knob_start[2], az=az_options, floor=p_knob_start[2] - 0.02)
        if not plan.ok:
            return s.fail('unreachable')
            
        # Pick without lifting straight up, as it's hinged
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
        # Once open, chest is likely seen as a tray
        chest = sc.find('tray')
        if chest is None:
            # Fallback: find the largest block that isn't our cube
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            # If there are multiple blocks, the cube is usually the smaller one
            blocks.sort(key=lambda b: b.length * b.width, reverse=True)
            chest = blocks[0]
            cube = blocks[1] if len(blocks) > 1 else None
        else:
            cube = sc.find('block', exclude=[chest])

        if cube is None:
            return s.fail('perception')

    with step(r, 'place_cube') as s:
        if chest.kind == 'tray':
            # Floor of chest is 4mm thick
            dest = place_in(chest, cube, floor=0.004)
        else:
            # Fallback for non-tray chest (using openings)
            ops = openings(chest)
            if not ops:
                return s.fail('perception')
            dest = place_in_opening(chest, ops[0], cube)
            
        held, why = pick_for(r, cube, dest, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Use identity tracking to find the lid, which might now be seen as a 'board'
        lid_open = sc.get(lid.id)
        if lid_open is None:
            # Fallback to color/type search near the chest
            lid_open = sc.find('board', color=lid.color, near=chest.center)
            if lid_open is None:
                lid_open = sc.find('block', color=lid.color, near=chest.center)
                if lid_open is None:
                    return s.fail('perception')
            
        p_knob_open = get_knob_pos(1.92)
        az_options = [np.arctan2(depth_vec_xy[1], depth_vec_xy[0]) + np.pi/2, 
                      np.arctan2(depth_vec_xy[1], depth_vec_xy[0]) - np.pi/2]
        
        plan = plan_grasp(r, p_knob_open[:2], 0.018, p_knob_open[2], 
                          z=p_knob_open[2], az=az_options, floor=p_knob_open[2] - 0.02)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        def close_motion(u):
            theta = 1.92 * (1.0 - u)
            return get_knob_pos(theta), held.R()
            
        ok, worst = r.follow(lambda u: close_motion(u)[0], lambda u: close_motion(u)[1], T=4.0)
        
        r.open(held.plan.gap_open)
        r.home()

    return None
