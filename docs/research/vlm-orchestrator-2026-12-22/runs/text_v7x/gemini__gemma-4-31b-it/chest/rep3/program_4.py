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

        # Define the hinge and motion geometry
        # lid.box.u is the axis along the hinge.
        # lid.box.v is the axis across the lid.
        if lid.box:
            u = lid.box.u
            v = lid.box.v
            width = lid.box.size[1] # short side
        else:
            # Fallback for cases without a box record
            u = lid.axis
            v = lid.normal
            width = lid.width

        # The chest's front faces the arm's base. The hinge is at the back.
        # v_back should point from the center to the back edge (away from the base).
        v_back = v if np.dot(v, lid.center) > 0 else -v
        
        # Hinge point (pivot of the arc) - center of the back top edge
        hinge_xy = lid.center + (width / 2) * v_back
        hinge_pos = np.r_[hinge_xy, lid.top]
        
        # Knob initial position
        knob_pos = np.r_[lid.knob.center, lid.knob.top]
        
        # Hinge axis (unit vector along the back edge, 3D)
        axis = np.r_[u, 0]
        
        # Radius vector from hinge to knob
        r_vec = knob_pos - hinge_pos
        
        s.note(hinge_pos=hinge_pos, knob_pos=knob_pos, axis=axis)

    def get_arc_pos(theta):
        """Returns the position of the knob after rotating by theta radians around the hinge axis."""
        # Rodrigues' rotation formula: P = H + r*cos(theta) + (axis x r)*sin(theta)
        return hinge_pos + r_vec * np.cos(theta) + np.cross(axis, r_vec) * np.sin(theta)

    def arc_motion(ref_local, az, peak_theta, reverse=False):
        """u in [0, 1] -> (hand position, hand orientation)."""
        R = topdown_R(az)
        def at(u):
            # If reverse, go from peak_theta back to 0
            theta = peak_theta * (1 - u) if reverse else peak_theta * u
            pos = get_arc_pos(theta)
            # TCP = pos - R @ ref_local
            tcp_pos = pos - R @ ref_local
            return tcp_pos, R
        return at

    def find_knob_grasp(attempt, target_theta=np.radians(100), is_closing=False):
        """Searches for a grasp that allows the entire arc motion."""
        phi = np.arctan2(lid.knob.center[1], lid.knob.center[0])
        
        # Try a few grip heights on the knob ball
        for z_offset in [0, 0.005]:
            z = lid.knob.top + z_offset
            
            def whole_way(plan):
                at_fn = arc_motion(plan.ref_local, plan.az, target_theta, reverse=is_closing)
                q, worst = plan.q_at, 0.0
                for u in np.linspace(0, 1, 12):
                    p, R = at_fn(u)
                    q, off, turned = r.ik(p, R, q)
                    worst = max(worst, off + 0.02 * turned)
                return worst < 0.004, 50 * worst
            
            # Grasp ball from above, jaws square to the motion (roughly perpendicular to the lid's long axis)
            plan = plan_grasp(r, lid.knob.center, lid.knob.radius * 2, lid.knob.top, 
                              z=z, az=[phi + np.pi/2, phi - np.pi/2], check=whole_way)
            if plan.ok:
                return plan
        return plan

    # --- 2. Open the lid ---
    with step(r, 'open_lid') as s:
        # We want to swing it open to about 100 degrees
        theta_open = np.radians(100)
        held_knob, why = pick(r, lambda attempt: find_knob_grasp(attempt, theta_open), retries=1)
        if held_knob is None:
            return s.fail(why)
        
        at_open = arc_motion(held_knob.ref_local, held_knob.plan.az, theta_open)
        
        # Small lift first
        r.move_line(r.tcp() + np.r_[0, 0, 0.02], held_knob.R(), 0.5)
        
        ok, worst = r.follow(lambda u: at_open(u)[0], lambda u: at_open(u)[1], T=4.0, w_rot=0.5)
        s.note(followed=ok, worst_mm=1000 * worst)
        
        let_go(r, held_knob)
        r.home()

    # --- 3. Put the cube into the chest ---
    with step(r, 'put_cube') as s:
        sc = see(r)
        # After opening, the chest interior should be seen as a tray
        chest = sc.find('tray')
        if chest is None:
            # Fallback: look for the block that isn't the cube
            chest = sc.find('block', exclude=[cube])
            if chest is None:
                return s.fail('perception')
        
        # Update cube reference from latest look
        cube_now = sc.get(cube) or sc.find('block', exclude=chest)
        if cube_now is None:
            return s.fail('perception')

        # Use place_in if it's a tray, otherwise place_at center
        if chest.kind == 'tray':
            dest_cube = place_in(chest, cube_now, floor=0.004)
        else:
            # Reference point for a cube is the center of its underside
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
        
        # Current knob position is at theta_open
        knob_open_pos = get_arc_pos(theta_open)
        
        def find_closing_grasp(attempt):
            # Grasp the knob while it's open and plan the reverse arc
            phi = np.arctan2(knob_open_pos[1], knob_open_pos[0])
            
            def whole_way(plan):
                at_rev = arc_motion(plan.ref_local, plan.az, theta_open, reverse=True)
                q, worst = plan.q_at, 0.0
                for u in np.linspace(0, 1, 12):
                    p, R = at_rev(u)
                    q, off, turned = r.ik(p, R, q)
                    worst = max(worst, off + 0.02 * turned)
                return worst < 0.004, 50 * worst

            return plan_grasp(r, knob_open_pos[:2], lid_now.knob.radius * 2, knob_open_pos[2], 
                              z=knob_open_pos[2], az=[phi + np.pi/2, phi - np.pi/2], check=whole_way)

        held_knob_close, why = pick(r, find_closing_grasp, retries=1)
        if held_knob_close is None:
            return s.fail(why)
        
        # Reverse arc motion: u=0 is theta=100, u=1 is theta=0
        at_close = arc_motion(held_knob_close.ref_local, held_knob_close.plan.az, theta_open, reverse=True)

        ok, worst = r.follow(lambda u: at_close(u)[0], lambda u: at_close(u)[1], T=4.0, w_rot=0.5)
        s.note(followed=ok, worst_mm=1000 * worst)
        
        let_go(r, held_knob_close)
        r.home()

    return None

