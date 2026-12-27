from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    Sequence: Open lid -> Place cube in chest -> Close lid.
    
    The chest is a box with a hinged lid. The lid is opened by a ball knob.
    Because the lid is a ball, we can keep the hand orientation constant while 
    following the arc of the hinge.
    """

    # --- 1. Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        cube = sc.find('block', exclude=lid)
        if cube is None:
            return s.fail('perception')

        lid_id = lid.id
        cube_id = cube.id
        
        # Lid geometry to find the hinge and interior
        # lid.center is the knob center.
        # Lid is rectangular; length is the width of the chest, width is the depth.
        # lid.box.u is the long axis (width), lid.box.v is the short axis (depth).
        # The chest faces the arm, so v_back (pointing away from arm) is our depth axis.
        v_back = lid.box.v if np.dot(lid.box.v, lid.center) > 0 else -lid.box.v
        
        # Knob is 1 cm from front edge. Hinge is at the back edge.
        # lid.box.width is the depth of the lid.
        hinge_xy = lid.center + (lid.box.width - 0.01) * v_back
        # Interior center is roughly halfway between front (knob - 0.01*v_back) and back.
        interior_xy = lid.center + (lid.box.width / 2 - 0.01) * v_back
        
        # Hinge is at the back top edge.
        plate_top = lid.knob.base_top
        hinge_pos = np.r_[hinge_xy, plate_top]
        # Knob center is approximately at lid.center (xy) and its height.
        knob_pos = np.r_[lid.center, lid.knob.base_top + lid.knob.radius]
        
        # Rotation axis is the lid's long axis (u)
        rot_axis = np.r_[lid.box.u, 0]
        r_vec = knob_pos - hinge_pos
        
        s.note(hinge_pos=hinge_pos, knob_pos=knob_pos, rot_axis=rot_axis, interior_xy=interior_xy)

    def get_arc_pos(theta):
        """Rotates knob_pos around hinge_pos by theta rad around rot_axis."""
        cos_t = np.cos(theta)
        sin_t = np.sin(theta)
        # Rodrigues rotation formula: P' = H + r*cos(theta) + (axis x r)*sin(theta)
        return hinge_pos + r_vec * cos_t + np.cross(rot_axis, r_vec) * sin_t

    def arc_motion_fn(ref_local, R, peak_theta, reverse=False):
        """u in [0, 1] -> (hand position, hand orientation)."""
        def at(u):
            theta = peak_theta * (1 - u) if reverse else peak_theta * u
            pos = get_arc_pos(theta)
            # Hand position p is such that the reference point (knob center) is at pos.
            return pos - R @ ref_local, R
        return at

    def find_knob_grasp(target_theta, is_closing=False):
        """Searches for a grasp that allows the entire arc motion."""
        p_start = get_arc_pos(target_theta if is_closing else 0)
        phi = np.arctan2(p_start[1], p_start[0])
        
        for z_off in [0, -0.005, 0.005]:
            z_grip = p_start[2] + z_off
            for az_off in [np.pi/2, -np.pi/2]:
                az = phi + az_off
                
                def whole_way(plan):
                    at_fn = arc_motion_fn(plan.ref_local, plan.R, target_theta, reverse=is_closing)
                    q, worst = plan.q_at, 0.0
                    for u in np.linspace(0, 1, 12):
                        p, R = at_fn(u)
                        q, off, turned = r.ik(p, R, q)
                        worst = max(worst, off + 0.02 * turned)
                    return worst < 0.01, 50 * worst
                
                # Knob ball is ~15-18mm; width=0.022 provides some clearance for the ball.
                plan = plan_grasp(r, p_start[:2], 0.022, p_start[2] + 0.01, 
                                  z=z_grip, az=[az], ref=p_start, check=whole_way)
                if plan.ok:
                    return plan
        return None

    # --- 2. Open the Lid ---
    with step(r, 'open_lid') as s:
        theta_open = np.radians(105)
        plan = find_knob_grasp(theta_open)
        if plan is None:
            return s.fail('unreachable')
        
        # Knob is a ball; use track_max=None to avoid false 'dropped' reports.
        held_knob, why = pick(r, lambda attempt: plan, retries=1, track_max=None, check_before_lift=True)
        if held_knob is None:
            return s.fail(why)
        
        at_open = arc_motion_fn(held_knob.ref_local, held_knob.R(), theta_open)
        r.move_line(*at_open(0), T=1.0)
        ok, worst = r.follow(lambda u: at_open(u)[0], lambda u: at_open(u)[1], T=6.0, w_rot=0.5)
        s.note(followed=ok, worst_mm=1000 * worst)
        
        let_go(r, held_knob)
        r.home()

    # --- 3. Put the Cube into the Chest ---
    with step(r, 'put_cube') as s:
        sc = see(r)
        cube_now = sc.get(cube_id)
        if cube_now is None:
            return s.fail('perception')
        
        # Interior floor is 4mm above the table.
        dest_cube = place_at(interior_xy, z=0.004)
        
        def find_cube_grasp(attempt):
            phi = np.arctan2(cube_now.center[1], cube_now.center[0])
            for az in [phi + np.pi/2, phi - np.pi/2, 0, np.pi/2]:
                # Fix: pose() requires a 3-D point. Use np.r_[xy, z].
                plan = plan_grasp(r, cube_now.center, cube_now.width, cube_now.top, 
                                  z=cube_now.top / 2, az=az, 
                                  later=[pose(np.r_[dest_cube.xy, dest_cube.z], 0)])
                if plan.ok:
                    return plan
            return None

        held_cube, why = pick(r, find_cube_grasp, retries=1)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- 4. Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Re-acquire lid to ensure fresh measurements after the cube placement.
        lid_now = sc.get(lid_id)
        if lid_now is None:
            s.note(lid_not_seen=True)
        
        plan_close = find_knob_grasp(theta_open, is_closing=True)
        if plan_close is None:
            return s.fail('unreachable')
            
        held_knob_close, why = pick(r, lambda attempt: plan_close, retries=1, track_max=None, check_before_lift=True)
        if held_knob_close is None:
            return s.fail(why)
        
        at_close = arc_motion_fn(held_knob_close.ref_local, held_knob_close.R(), theta_open, reverse=True)
        r.move_line(*at_close(0), T=1.0)
        ok, worst = r.follow(lambda u: at_close(u)[0], lambda u: at_close(u)[1], T=6.0, w_rot=0.5)
        s.note(followed=ok, worst_mm=1000 * worst)
        
        let_go(r, held_knob_close)
        r.home()

    return None

