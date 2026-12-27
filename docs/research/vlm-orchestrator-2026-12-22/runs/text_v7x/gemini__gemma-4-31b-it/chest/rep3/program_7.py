from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    Sequence: Open lid -> Place cube in chest -> Close lid.
    """

    # --- 1. Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        cube = sc.find('block', exclude=lid)
        if cube is None:
            return s.fail('perception')

        # Lid geometry
        # lid.center is the knob's center (xy).
        # lid.box.v is the unit vector across the lid (depth direction).
        # The chest is in front of the robot, so the hinge is at the back.
        v_axis = lid.box.v
        v_back = v_axis if np.dot(v_axis, lid.center) > 0 else -v_axis
        
        # Knob is 1 cm from the front edge. Depth of lid is lid.width.
        # Hinge is at the back edge.
        hinge_xy = lid.center + (lid.width - 0.01) * v_back
        hinge_pos = np.r_[hinge_xy, lid.plate_top]
        
        # Knob ball center: radius below the top.
        knob_radius = lid.knob.radius
        knob_pos = np.r_[lid.center, lid.knob.top - knob_radius]
        
        # Rotation axis is the long side of the lid (the hinge line).
        rot_axis = np.r_[lid.box.u, 0]
        
        # Vector from hinge to knob.
        r_vec = knob_pos - hinge_pos
        
        s.note(hinge_pos=hinge_pos, knob_pos=knob_pos, rot_axis=rot_axis)

    def get_arc_pos(theta):
        """Rotates knob_pos around hinge_pos by theta rad around rot_axis."""
        # Rodrigues' rotation formula
        cos_t = np.cos(theta)
        sin_t = np.sin(theta)
        return hinge_pos + r_vec * cos_t + np.cross(rot_axis, r_vec) * sin_t

    def arc_motion_fn(ref_local, R, peak_theta, reverse=False):
        """u in [0, 1] -> (hand position, hand orientation)."""
        def at(u):
            theta = peak_theta * (1 - u) if reverse else peak_theta * u
            pos = get_arc_pos(theta)
            # TCP position is knob position minus the offset of the knob in the hand
            return pos - R @ ref_local, R
        return at

    def find_knob_grasp(target_theta, is_closing=False):
        """Searches for a grasp that allows the entire arc motion."""
        # Starting point for the grasp (where knob is when we pick it)
        p_start = get_arc_pos(target_theta if is_closing else 0)
        phi = np.arctan2(p_start[1], p_start[0])
        
        # Search through potential grip heights and closing azimuths
        for z_grip in [p_start[2], p_start[2] - 0.005, p_start[2] + 0.005]:
            # Try azimuths: perpendicular to radial, along radial, etc.
            for az_off in [np.pi/2, -np.pi/2, 0, np.pi]:
                az = phi + az_off
                
                def whole_way(plan):
                    # Use the plan's orientation throughout the motion
                    at_fn = arc_motion_fn(plan.ref_local, plan.R, target_theta, reverse=is_closing)
                    q, worst = plan.q_at, 0.0
                    for u in np.linspace(0, 1, 12):
                        p, R = at_fn(u)
                        q, off, turned = r.ik(p, R, q)
                        worst = max(worst, off + 0.02 * turned)
                    return worst < 0.008, 50 * worst
                
                # Ball is ~16mm. We grip it slightly above the center.
                plan = plan_grasp(r, p_start[:2], 0.018, p_start[2] + 0.01, 
                                  z=z_grip, az=[az], ref=p_start, check=whole_way)
                if plan.ok:
                    return plan
        return None

    # --- 2. Open the lid ---
    with step(r, 'open_lid') as s:
        theta_open = np.radians(100)
        
        plan = find_knob_grasp(theta_open)
        if plan is None:
            return s.fail('unreachable')
        
        held_knob, why = pick(r, lambda attempt: plan, retries=1)
        if held_knob is None:
            return s.fail(why)
        
        # Execute arc motion
        at_open = arc_motion_fn(held_knob.ref_local, held_knob.R(), theta_open)
        r.move_line(*at_open(0), T=1.0)
        ok, worst = r.follow(lambda u: at_open(u)[0], lambda u: at_open(u)[1], T=4.0, w_rot=0.5)
        s.note(followed=ok, worst_mm=1000 * worst)
        
        let_go(r, held_knob)
        r.home()

    # --- 3. Put the cube into the chest ---
    with step(r, 'put_cube') as s:
        sc = see(r)
        # Chest should now be recognized as a tray (open top)
        chest = sc.find('tray')
        if chest is None:
            # Fallback to finding the chest as a block
            chest = sc.find('block', exclude=[cube])
            if chest is None:
                return s.fail('perception')
        
        cube_now = sc.get(cube) or sc.find('block', exclude=chest)
        if cube_now is None:
            return s.fail('perception')

        # Place cube inside the chest
        if chest.kind == 'tray':
            dest_cube = place_in(chest, cube_now, floor=0.004)
        else:
            dest_cube = place_at(chest.center, z=0.004)
            
        held_cube, why = pick_for(r, cube_now, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- 4. Close the lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        lid_now = sc.get(lid) or sc.find('lid')
        if lid_now is None:
            return s.fail('perception')
        
        # Grasp knob at open position and swing it shut
        plan_close = find_knob_grasp(theta_open, is_closing=True)
        if plan_close is None:
            return s.fail('unreachable')
            
        held_knob_close, why = pick(r, lambda attempt: plan_close, retries=1)
        if held_knob_close is None:
            return s.fail(why)
        
        at_close = arc_motion_fn(held_knob_close.ref_local, held_knob_close.R(), theta_open, reverse=True)
        r.move_line(*at_close(0), T=1.0)
        ok, worst = r.follow(lambda u: at_close(u)[0], lambda u: at_close(u)[1], T=4.0, w_rot=0.5)
        s.note(followed=ok, worst_mm=1000 * worst)
        
        let_go(r, held_knob_close)
        r.home()

    return None

