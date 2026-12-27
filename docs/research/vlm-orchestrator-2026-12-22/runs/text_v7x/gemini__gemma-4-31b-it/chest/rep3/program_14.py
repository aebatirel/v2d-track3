from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    Sequence: 
    1. Open lid by its knob.
    2. Put cube into the chest.
    3. Close lid by its knob.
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
        chest_id = lid.on.id if lid.on else None
        
        # Determine hinge geometry
        # lid.center is the knob center. 
        # Lid axis: lid.box.u is long (width), lid.box.v is short (depth).
        # Chest faces the arm, so the depth axis v_back points away from the arm's base.
        v_back = lid.box.v if np.dot(lid.box.v, lid.center) > 0 else -lid.box.v
        
        # Knob is 1 cm from front edge. Lid depth is lid.box.width.
        # Hinge is at the back edge.
        hinge_xy = lid.center + (lid.box.width - 0.01) * v_back
        
        # Hinge is at the back top edge of the chest.
        plate_top = lid.knob.base_top
        hinge_pos = np.r_[hinge_xy, plate_top]
        
        # Knob center is at lid.center (xy) and its height.
        knob_pos = np.r_[lid.center, lid.knob.base_top + lid.knob.radius]
        
        # Rotation axis is the lid's long axis (u).
        rot_axis = np.r_[lid.box.u, 0]
        r_vec = knob_pos - hinge_pos
        
        s.note(hinge_pos=hinge_pos, knob_pos=knob_pos, rot_axis=rot_axis)

    def get_arc_pos(theta):
        """Rotates knob_pos around hinge_pos by theta rad around rot_axis."""
        cos_t = np.cos(theta)
        sin_t = np.sin(theta)
        # Rodrigues rotation formula
        return hinge_pos + r_vec * cos_t + np.cross(rot_axis, r_vec) * sin_t

    def arc_motion_fn(ref_local, R, peak_theta, reverse=False):
        """u in [0, 1] -> (hand position, hand orientation)."""
        def at(u):
            theta = peak_theta * (1 - u) if reverse else peak_theta * u
            pos = get_arc_pos(theta)
            return pos - R @ ref_local, R
        return at

    def find_knob_grasp(target_theta, is_closing=False):
        """Searches for a grasp that allows the entire arc motion."""
        p_start = get_arc_pos(target_theta if is_closing else 0)
        phi = np.arctan2(p_start[1], p_start[0])
        
        # Try a few grip heights and azimuths.
        for z_off in [0, -0.005, 0.005]:
            z_grip = p_start[2] + z_off
            for az_off in [np.pi/2, -np.pi/2]:
                az = phi + az_off
                
                def whole_way(plan):
                    at_fn = arc_motion_fn(plan.ref_local, plan.R, target_theta, reverse=is_closing)
                    q, worst = plan.q_at, 0.0
                    for u in np.linspace(0, 1, 10):
                        p, R_cur = at_fn(u)
                        q, off, turned = r.ik(p, R_cur, q)
                        worst = max(worst, off + 0.02 * turned)
                    return worst < 0.01, 50 * worst
                
                # Grasp width slightly larger than knob (15-18mm) to avoid knocking.
                plan = plan_grasp(r, p_start[:2], 0.03, p_start[2] + 0.01, 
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
        
        # track_max=None because the knob is a ball and might shift in the jaws.
        held_knob, why = pick(r, lambda attempt: plan, retries=1, track_max=None, check_before_lift=True)
        if held_knob is None:
            return s.fail(why)
        
        at_open = arc_motion_fn(held_knob.ref_local, held_knob.R(), theta_open)
        r.move_line(*at_open(0), T=1.0)
        ok, worst = r.follow(lambda u: at_open(u)[0], lambda u: at_open(u)[1], T=5.0, w_rot=0.5)
        s.note(followed=ok, worst_mm=1000 * worst)
        
        let_go(r, held_knob)
        r.home()

    # --- 3. Put the Cube into the Chest ---
    with step(r, 'put_cube') as s:
        sc = see(r)
        cube_now = sc.get(cube_id)
        if cube_now is None:
            return s.fail('perception')
        
        # Identify chest for place_in.
        chest = sc.find('block', exclude=cube_now)
        if chest is None:
            # Fallback: use calculated interior center if chest not found as block
            v_back = lid.box.v if np.dot(lid.box.v, lid.center) > 0 else -lid.box.v
            interior_xy = lid.center + (lid.box.width / 2 - 0.01) * v_back
            dest_cube = place_at(interior_xy, z=0.004)
        else:
            # Using place_in is generally more robust.
            dest_cube = place_in(chest, cube_now, floor=0.004)
        
        # Use pick_for for better robustness than manual plan_grasp for blocks.
        held_cube, why = pick_for(r, cube_now, dest_cube, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- 4. Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Use the stored geometry for the closing arc since lid may no longer be 'lid' type.
        plan_close = find_knob_grasp(theta_open, is_closing=True)
        if plan_close is None:
            return s.fail('unreachable')
            
        held_knob_close, why = pick(r, lambda attempt: plan_close, retries=1, track_max=None, check_before_lift=True)
        if held_knob_close is None:
            return s.fail(why)
        
        at_close = arc_motion_fn(held_knob_close.ref_local, held_knob_close.R(), theta_open, reverse=True)
        r.move_line(*at_close(0), T=1.0)
        ok, worst = r.follow(lambda u: at_close(u)[0], lambda u: at_close(u)[1], T=5.0, w_rot=0.5)
        s.note(followed=ok, worst_mm=1000 * worst)
        
        let_go(r, held_knob_close)
        r.home()

    return None

