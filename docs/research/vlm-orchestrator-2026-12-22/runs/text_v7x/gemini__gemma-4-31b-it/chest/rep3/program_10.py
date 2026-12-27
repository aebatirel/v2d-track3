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
        
        # Identify the chest. The lid is 'on' the chest.
        chest = lid.on
        if chest is None:
            # Fallback: the largest block under the lid.
            blocks = sc.all(kind='block', exclude=cube)
            if blocks:
                chest = blocks[0]
            else:
                return s.fail('perception')
        chest_id = chest.id

        # Lid geometry: lid.center is the knob center (per API).
        # lid.width is the depth (short axis). lid.box.v is the unit vector along that axis.
        v_axis = lid.box.v
        # The chest front faces the base, so the hinge (back) is further from the base.
        v_back = v_axis if np.dot(v_axis, lid.center) > 0 else -v_axis
        
        # Distance from knob to front edge is 0.01m. 
        # Total depth is lid.width. Distance knob to hinge (back edge) is lid.width - 0.01.
        hinge_xy = lid.center + (lid.width - 0.01) * v_back
        
        # Lid plate top height.
        plate_top = lid.top - 0.004 if hasattr(lid, 'top') else 0.04
        hinge_pos = np.r_[hinge_xy, plate_top]
        
        # Knob ball center.
        knob_radius = lid.knob.radius
        knob_z = lid.knob.top - knob_radius
        knob_pos = np.r_[lid.center, knob_z]
        
        # Rotation axis (hinge line) is the lid's long axis.
        rot_axis = np.r_[lid.box.u, 0]
        r_vec = knob_pos - hinge_pos
        
        s.note(hinge_pos=hinge_pos, knob_pos=knob_pos, rot_axis=rot_axis)

    def get_arc_pos(theta):
        """Rotates knob_pos around hinge_pos by theta rad around rot_axis."""
        cos_t = np.cos(theta)
        sin_t = np.sin(theta)
        return hinge_pos + r_vec * cos_t + np.cross(rot_axis, r_vec) * sin_t

    def arc_motion_fn(ref_local, R, peak_theta, reverse=False):
        """u in [0, 1] -> (hand position, hand orientation)."""
        def at(u):
            theta = peak_theta * (1 - u) if reverse else peak_theta * u
            pos = get_arc_pos(theta)
            # Hand position p is such that ref_local is at pos.
            return pos - R @ ref_local, R
        return at

    def find_knob_grasp(target_theta, is_closing=False):
        """Searches for a grasp that allows the entire arc motion."""
        # Current position of the knob.
        p_start = get_arc_pos(target_theta if is_closing else 0)
        phi = np.arctan2(p_start[1], p_start[0])
        
        # Knob is a ball 15-18mm. Try a few grip heights and azimuths.
        for z_off in [0, -0.005]:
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
                    return worst < 0.008, 50 * worst
                
                plan = plan_grasp(r, p_start[:2], 0.020, p_start[2] + 0.01, 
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
        
        # Ball knobs are smooth; track_max=None allows for rotation in the grip.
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
        # Identify chest again (might be seen as tray now that lid is open).
        chest_now = sc.get(chest_id) or sc.find('tray') or sc.find('block', exclude=(cube_id, lid_id))
        if chest_now is None:
            return s.fail('perception')
        
        cube_now = sc.get(cube_id) or sc.find('block', exclude=(chest_now, lid_id))
        if cube_now is None:
            return s.fail('perception')

        # place_in works for trays; otherwise we center on the chest.
        if chest_now.kind == 'tray':
            dest_cube = place_in(chest_now, cube_now, floor=0.004)
        else:
            # Use chest center, ensuring it's inside the walls.
            dest_cube = place_at(chest_now.center, z=0.004)
            
        held_cube, why = pick_for(r, cube_now, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- 4. Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Lid might change kind when open.
        lid_now = sc.get(lid_id)
        if lid_now is None:
            # Find the part nearest to the expected open position.
            lid_now = sc.find('block', near=get_arc_pos(theta_open), within=0.15)
        
        if lid_now is None:
            return s.fail('perception')
        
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

