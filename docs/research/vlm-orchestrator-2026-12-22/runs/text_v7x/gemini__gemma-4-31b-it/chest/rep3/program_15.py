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
        
        # Lid dimensions: width is the short dimension (depth of chest)
        # Chest faces the arm, so depth vector v_back points away from base.
        # We determine v_back by picking the axis that aligns with the vector from base.
        v_chest = lid.center / np.linalg.norm(lid.center)
        v_back = lid.box.v if np.dot(lid.box.v, v_chest) > 0 else -lid.box.v
        
        # Hinge is at the back edge of the chest. 
        # Knob is at lid.center, 1cm from front edge of lid.
        # Lid depth is lid.box.width.
        # Back edge of lid is approx: lid.center + (lid.box.width - 0.01) * v_back.
        # Hinge is slightly inside the lid's back edge.
        hinge_xy = lid.center + (lid.box.width - 0.012) * v_back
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
            # The reference point for a knob held by a ball is the center of the ball
            return pos - R @ ref_local, R
        return at

    def find_knob_grasp(target_theta, is_closing=False):
        """Searches for a grasp that allows the entire arc motion."""
        # Start position of the grab: 0 for opening, target_theta for closing.
        p_start = get_arc_pos(target_theta if is_closing else 0)
        phi = np.arctan2(p_start[1], p_start[0])
        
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
                    return worst < 0.015, 50 * worst # Increased tolerance for flexibility
                
                # Knob is ~16mm. Grasp width ~30mm is safe.
                plan = plan_grasp(r, p_start[:2], 0.03, p_start[2] + 0.01, 
                                  z=z_grip, az=[az], ref=p_start, check=whole_way)
                if plan.ok:
                    return plan
        return None

    # --- 2. Open the Lid ---
    with step(r, 'open_lid') as s:
        theta_open = np.radians(95) # Use 95 deg to ensure it's clear but reachable
        plan = find_knob_grasp(theta_open)
        if plan is None:
            return s.fail('unreachable')
        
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
        
        # Target is inside the chest. To avoid 'occupied' error from walls,
        # we target a point shifted slightly back from the knob's xy.
        # lid.center is 1cm from front; chest depth is ~6cm. 3cm back is well inside.
        interior_xy = lid.center + 0.03 * v_back
        
        # Use place_at since place_in doesn't support 'block' containers.
        # Use floor=0.004 from task.
        dest_cube = place_at(interior_xy, z=0.004)
        
        held_cube, why = pick_for(r, cube_now, dest_cube, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- 4. Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # The lid might be seen as a different kind now, but we have its properties.
        # Recalculate current knob position at theta_open.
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

