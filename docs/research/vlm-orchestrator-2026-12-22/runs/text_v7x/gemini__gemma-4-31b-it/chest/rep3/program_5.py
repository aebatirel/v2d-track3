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

        # The chest's front faces the arm's base. Hinge is at the back top edge.
        # lid.box.u: axis along the hinge (long side)
        # lid.box.v: axis across the lid (depth)
        if lid.box:
            u_axis = lid.box.u
            v_axis = lid.box.v
            depth = lid.box.size[1] # Short side is the depth
        else:
            u_axis = lid.axis
            v_axis = lid.normal
            depth = lid.width

        # Determine which direction along v_axis points to the back
        # The chest is roughly in front of the robot, so the back is further from origin.
        v_back = v_axis if np.dot(v_axis, lid.center) > 0 else -v_axis
        
        # Hinge position: center of the back top edge
        hinge_xy = lid.center + (depth / 2) * v_back
        hinge_pos = np.r_[hinge_xy, lid.top]
        
        # Knob starting position
        knob_pos = np.r_[lid.knob.center, lid.knob.top - 0.01] # Approximate middle of ball
        
        # Rotation axis for the lid (unit vector along the back edge)
        rot_axis = np.r_[u_axis, 0]
        
        # Vector from hinge to knob
        r_vec = knob_pos - hinge_pos
        
        s.note(hinge_pos=hinge_pos, knob_pos=knob_pos, rot_axis=rot_axis)

    def get_arc_pos(theta):
        """Rotates knob_pos around hinge_pos by theta rad around rot_axis."""
        # Rodrigues' rotation formula: P' = H + r*cos(t) + (axis x r)*sin(t)
        return hinge_pos + r_vec * np.cos(theta) + np.cross(rot_axis, r_vec) * np.sin(theta)

    def arc_motion_fn(ref_local, az, peak_theta, reverse=False):
        """Returns a function mapping u [0, 1] to (TCP position, orientation)."""
        R = topdown_R(az)
        def at(u):
            theta = peak_theta * (1 - u) if reverse else peak_theta * u
            pos = get_arc_pos(theta)
            # TCP = Point_on_Part - Rotation @ offset_from_TCP_to_Point
            return pos - R @ ref_local, R
        return at

    def find_knob_grasp(attempt, target_theta=np.radians(100), is_closing=False):
        """Searches for a grasp that allows the entire arc motion."""
        # Starting/Ending point for the grasp
        p_start = get_arc_pos(target_theta if is_closing else 0)
        phi = np.arctan2(p_start[1], p_start[0])
        
        # Try different grip heights (ball is ~15-18mm)
        for z_offset in [0, -0.005, 0.005]:
            z_grip = p_start[2] + z_offset
            
            def whole_way(plan):
                at_fn = arc_motion_fn(plan.ref_local, plan.az, target_theta, reverse=is_closing)
                q, worst = plan.q_at, 0.0
                for u in np.linspace(0, 1, 10):
                    p, R = at_fn(u)
                    q, off, turned = r.ik(p, R, q)
                    worst = max(worst, off + 0.02 * turned)
                # Relax tolerance slightly to avoid 'unreachable' on tiny offsets
                return worst < 0.01, 50 * worst
            
            # Try grasps perpendicular to the arm's radial direction
            plan = plan_grasp(r, p_start[:2], lid.knob.radius * 2, p_start[2] + 0.01, 
                              z=z_grip, az=[phi + np.pi/2, phi - np.pi/2], check=whole_way)
            if plan.ok:
                return plan
        return plan

    # --- 2. Open the lid ---
    with step(r, 'open_lid') as s:
        theta_open = np.radians(100)
        # We pick the knob and swing it open
        held_knob, why = pick(r, lambda attempt: find_knob_grasp(attempt, theta_open), retries=1)
        if held_knob is None:
            return s.fail(why)
        
        at_open = arc_motion_fn(held_knob.ref_local, held_knob.plan.az, theta_open)
        
        # Move to start and follow arc
        r.move_line(*at_open(0), T=1.0)
        ok, worst = r.follow(lambda u: at_open(u)[0], lambda u: at_open(u)[1], T=4.0, w_rot=0.5)
        s.note(followed=ok, worst_mm=1000 * worst)
        
        let_go(r, held_knob)
        r.home()

    # --- 3. Put the cube into the chest ---
    with step(r, 'put_cube') as s:
        sc = see(r)
        # The open chest should appear as a tray
        chest = sc.find('tray')
        if chest is None:
            # Fallback to block if not identified as tray
            chest = sc.find('block', exclude=[cube])
            if chest is None:
                return s.fail('perception')
        
        cube_now = sc.get(cube) or sc.find('block', exclude=chest)
        if cube_now is None:
            return s.fail('perception')

        # place_in for tray or a custom place_at for block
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
        
        # The knob is now at theta_open
        held_knob_close, why = pick(r, lambda attempt: find_knob_grasp(attempt, theta_open, is_closing=True), retries=1)
        if held_knob_close is None:
            return s.fail(why)
        
        # Arc back to 0
        at_close = arc_motion_fn(held_knob_close.ref_local, held_knob_close.plan.az, theta_open, reverse=True)
        
        r.move_line(*at_close(0), T=1.0)
        ok, worst = r.follow(lambda u: at_close(u)[0], lambda u: at_close(u)[1], T=4.0, w_rot=0.5)
        s.note(followed=ok, worst_mm=1000 * worst)
        
        let_go(r, held_knob_close)
        r.home()

    return None


