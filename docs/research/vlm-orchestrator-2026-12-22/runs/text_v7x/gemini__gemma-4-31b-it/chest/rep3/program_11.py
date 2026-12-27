from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    Sequence: Open lid -> Place cube in chest -> Close lid.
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
        
        # Lid geometry
        # lid.center is the knob center.
        # lid.box.u is the long axis (chest width).
        # lid.box.v is the short axis (chest depth).
        # The front faces the base, so the depth axis pointing back is away from the base.
        v_back = lid.box.v if np.dot(lid.box.v, lid.center) > 0 else -lid.box.v
        
        # Distance from knob to front edge is 1 cm (0.01 m).
        # Lid total depth is lid.width.
        hinge_xy = lid.center + (lid.width - 0.01) * v_back
        interior_xy = lid.center + (lid.width / 2 - 0.01) * v_back
        
        # Heights: lid.knob.base_top is the plate's top.
        plate_top = lid.knob.base_top
        hinge_pos = np.r_[hinge_xy, plate_top]
        knob_pos = np.r_[lid.center, lid.knob.top - lid.knob.radius]
        
        # Rotation axis (hinge line) is the lid's long axis.
        rot_axis = np.r_[lid.box.u, 0]
        r_vec = knob_pos - hinge_pos
        
        s.note(hinge_pos=hinge_pos, knob_pos=knob_pos, rot_axis=rot_axis, interior_xy=interior_xy)

    def get_arc_pos(theta):
        """Rotates knob_pos around hinge_pos by theta rad around rot_axis."""
        cos_t = np.cos(theta)
        sin_t = np.sin(theta)
        # Rotation formula: P' = H + r*cos(theta) + (axis x r)*sin(theta)
        return hinge_pos + r_vec * cos_t + np.cross(rot_axis, r_vec) * sin_t

    def arc_motion_fn(ref_local, R, peak_theta, reverse=False):
        """u in [0, 1] -> (hand position, hand orientation)."""
        def at(u):
            theta = peak_theta * (1 - u) if reverse else peak_theta * u
            pos = get_arc_pos(theta)
            # Hand position p is such that the reference point (underside of knob) is at pos.
            return pos - R @ ref_local, R
        return at

    def find_knob_grasp(target_theta, is_closing=False):
        """Searches for a grasp that allows the entire arc motion."""
        # Current position of the knob.
        p_start = get_arc_pos(target_theta if is_closing else 0)
        phi = np.arctan2(p_start[1], p_start[0])
        
        # Try several grip heights and azimuths.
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
        
        # track_max=None for ball knob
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
        # Identify chest. It might now be seen as a 'tray' since the lid is open.
        chest_now = sc.find('tray') or sc.find('block', exclude=(cube_id, lid_id))
        if chest_now is None:
            # Fallback: use calculated interior_xy
            dest_cube = place_at(interior_xy, z=0.004)
        elif chest_now.kind == 'tray':
            dest_cube = place_in(chest_now, sc.get(cube_id), floor=0.004)
        else:
            dest_cube = place_at(chest_now.center, z=0.004)
            
        cube_now = sc.get(cube_id)
        if cube_now is None:
            return s.fail('perception')

        held_cube, why = pick_for(r, cube_now, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- 4. Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the lid/knob. It's likely a 'block' now.
        lid_now = sc.get(lid_id) or sc.find('block', near=get_arc_pos(theta_open), within=0.15)
        if lid_now is None:
            # If we can't see the lid, we try to grasp where the knob should be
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

