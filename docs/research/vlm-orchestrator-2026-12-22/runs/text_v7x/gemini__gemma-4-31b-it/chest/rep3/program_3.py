from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    Sequence: Open lid -> Place cube in chest -> Close lid.
    The lid is hinged at the back, so the knob moves in an arc.
    Since the knob is a ball, we can keep the hand orientation constant (vertical).
    """
    
    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        cube = sc.find('block', exclude=lid)
        if cube is None:
            return s.fail('perception')

        # Hinge is at the back top edge.
        # lid.box.u is the long axis (along the hinge).
        # lid.box.v is the short axis (depth).
        # v_back should point from center to the back edge (away from the base).
        v = lid.box.v if lid.box else lid.normal
        v_back = v * np.sign(v @ lid.center)
        
        # Hinge center point (pivot of the arc)
        hinge_xy = lid.center + (lid.width / 2) * v_back
        hinge_pos = np.r_[hinge_xy, lid.top]
        
        # Knob initial position
        knob_pos = np.r_[lid.knob.center, lid.knob.top]
        
        # Hinge axis (unit vector along the back edge)
        axis = lid.box.u if lid.box else np.r_[-v_back[1], v_back[0], 0]
        
        # Radius vector from hinge to knob
        r_vec = knob_pos - hinge_pos
        
        s.note(hinge_pos=hinge_pos, knob_pos=knob_pos, axis=axis)

    def get_arc_pos(theta):
        """Returns the position of the knob after rotating by theta radians around the hinge axis."""
        # Rodrigues' rotation formula: P = H + r*cos(theta) + (axis x r)*sin(theta)
        # (since axis . r = 0)
        return hinge_pos + r_vec * np.cos(theta) + np.cross(axis, r_vec) * np.sin(theta)

    def arc_motion(ref_local, az, peak_theta):
        """u in [0, 1] -> (hand position, hand orientation)."""
        # Hand stays vertical (R = topdown_R(az))
        R = topdown_R(az)
        def at(u):
            theta = peak_theta * u
            pos = get_arc_pos(theta)
            # TCP = pos - ref_local in world frame
            # But the library's follow/move_line expects the TCP position.
            # If the knob is the reference point, TCP is pos + rotation * offset.
            # Since we grasped the knob center, ref_local is the offset.
            tcp_pos = pos - R @ ref_local
            return tcp_pos, R
        return at

    def find_knob_grasp(attempt):
        """Searches for a grasp that allows the entire arc motion."""
        # We try a few heights for the grip on the knob
        for z_offset in [0, 0.005]:
            z = lid.knob.top + z_offset
            # Use the az of the knob's position relative to the base
            phi = np.arctan2(lid.knob.center[1], lid.knob.center[0])
            
            def whole_way(plan):
                at_fn = arc_motion(plan.ref_local, plan.az, np.radians(100))
                q, worst = plan.q_at, 0.0
                for u in np.linspace(0, 1, 12):
                    p, R = at_fn(u)
                    q, off, turned = r.ik(p, R, q)
                    worst = max(worst, off + 0.02 * turned)
                return worst < 0.004, 50 * worst
            
            plan = plan_grasp(r, lid.knob.center, lid.knob.radius * 2, lid.knob.top, 
                              z=z, az=[phi + np.pi/2, phi - np.pi/2], check=whole_way)
            if plan.ok:
                return plan
        return plan # Return the last one if none’s ok

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        held_knob, why = pick(r, find_knob_grasp, retries=1)
        if held_knob is None:
            return s.fail(why)
        
        at_open = arc_motion(held_knob.ref_local, held_knob.plan.az, np.radians(100))
        # Move straight up first to avoid scraping
        r.move_line(r.tcp() + np.r_[0, 0, 0.02], held_knob.R(), 0.5)
        
        ok, worst = r.follow(lambda u: at_open(u)[0], lambda u: at_open(u)[1], T=4.0, w_rot=0.5)
        s.note(followed=ok, worst_mm=1000 * worst)
        
        let_go(r, held_knob)
        r.home()

    # 3. Put the cube into the chest
    with step(r, 'put_cube') as s:
        sc = see(r)
        # After opening, the chest should be seen as a tray
        chest = sc.find('tray')
        if chest is None:
            # Fallback to the remaining block
            chest = sc.find('block', exclude=[cube])
            if chest is None:
                return s.fail('perception')
        
        # Update cube reference from latest look
        cube = sc.get(cube) or sc.find('block', exclude=chest)
        if cube is None:
            return s.fail('perception')

        if chest.kind == 'tray':
            dest_cube = place_in(chest, cube, floor=0.004)
        else:
            dest_cube = place_at(chest.center, z=chest.top + 0.004)
            
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        lid = sc.get(lid) or sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Grasp the knob in the open position
        # The current position is approximated by the end of the open arc
        knob_open_pos = get_arc_pos(np.radians(100))
        
        def find_closed_grasp(attempt):
            phi = np.arctan2(knob_open_pos[1], knob_open_pos[0])
            def whole_way(plan):
                # Motion in reverse: 100 -> 0
                def at_rev(u):
                    theta = np.radians(100) * (1 - u)
                    pos = get_arc_pos(theta)
                    return pos - topdown_R(plan.az) @ plan.ref_local, topdown_R(plan.az)
                
                q, worst = plan.q_at, 0.0
                for u in np.linspace(0, 1, 12):
                    p, R = at_rev(u)
                    q, off, turned = r.ik(p, R, q)
                    worst = max(worst, off + 0.02 * turned)
                return worst < 0.004, 50 * worst

            return plan_grasp(r, knob_open_pos[:2], lid.knob.radius * 2, knob_open_pos[2], 
                              z=knob_open_pos[2], az=[phi + np.pi/2, phi - np.pi/2], check=whole_way)

        held_knob, why = pick(r, find_closed_grasp, retries=1)
        if held_knob is None:
            return s.fail(why)
        
        # Reverse arc motion: u=0 is theta=100, u=1 is theta=0
        def at_close(u):
            theta = np.radians(100) * (1 - u)
            pos = get_arc_pos(theta)
            return pos - held_knob.R() @ held_knob.ref_local, held_knob.R()

        ok, worst = r.follow(lambda u: at_close(u)[0], lambda u: at_close(u)[1], T=4.0, w_rot=0.5)
        s.note(followed=ok, worst_mm=1000 * worst)
        
        let_go(r, held_knob)
        r.home()

    return None

