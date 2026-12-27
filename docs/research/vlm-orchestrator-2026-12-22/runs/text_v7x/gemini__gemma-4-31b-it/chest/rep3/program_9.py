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

        # Store identities and basic geometry
        lid_id = lid.id
        cube_id = cube.id
        
        # The lid is a rectangle. box.u is the long axis (hinge axis), box.v is the short axis (depth).
        # The chest's front faces the base, so the vector from the base to the chest 
        # roughly aligns with the front-to-back direction.
        v_axis = lid.box.v
        v_back = v_axis if np.dot(v_axis, lid.center) > 0 else -v_axis
        
        # Knob center (xy) is lid.center. Knob is 1 cm from the front edge.
        # Distance from knob to back edge = lid.width - 0.01.
        W = lid.width
        hinge_xy = lid.center + (W - 0.01) * v_back
        
        # Reference heights
        plate_top = lid.plate_top if hasattr(lid, 'plate_top') else lid.top - 0.004
        hinge_pos = np.r_[hinge_xy, plate_top]
        
        # Knob ball center
        knob_radius = lid.knob.radius
        knob_z = lid.knob.top - knob_radius
        knob_pos = np.r_[lid.center, knob_z]
        
        # Rotation axis (hinge line)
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
            return pos - R @ ref_local, R
        return at

    def find_knob_grasp(target_theta, is_closing=False):
        """Searches for a grasp that allows the entire arc motion."""
        # Grasp point: the knob at the current position (start of motion)
        p_start = get_arc_pos(target_theta if is_closing else 0)
        phi = np.arctan2(p_start[1], p_start[0])
        
        # Ball is 15-18mm. We use a 20mm grasp width.
        for z_grip in [p_start[2], p_start[2] - 0.005]:
            for az_off in [np.pi/2, -np.pi/2]:
                az = phi + az_off
                
                def whole_way(plan):
                    at_fn = arc_motion_fn(plan.ref_local, plan.R, target_theta, reverse=is_closing)
                    q, worst = plan.q_at, 0.0
                    for u in np.linspace(0, 1, 10):
                        p, R = at_fn(u)
                        q, off, turned = r.ik(p, R, q)
                        worst = max(worst, off + 0.02 * turned)
                    return worst < 0.01, 50 * worst
                
                plan = plan_grasp(r, p_start[:2], 0.020, p_start[2] + 0.01, 
                                  z=z_grip, az=[az], ref=p_start, check=whole_way)
                if plan.ok:
                    return plan
        return None

    # --- 2. Open the Lid ---
    with step(r, 'open_lid') as s:
        theta_open = np.radians(100)
        plan = find_knob_grasp(theta_open)
        if plan is None:
            return s.fail('unreachable')
        
        # track_max=None is essential for smooth ball knobs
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
        # Chest is either recognized as a tray or a block. 
        # It's the most stable part near the original lid position.
        chest = sc.find('tray')
        if chest is None:
            # Find the block that isn't the cube or the lid
            others = sc.all(kind='block', exclude=(cube_id, lid_id))
            if others:
                chest = others[0]
            else:
                # Fallback: nearest block to the hinge
                chest = sc.find('block', near=hinge_xy, within=0.15)
        
        if chest is None:
            return s.fail('perception')
        
        cube_now = sc.get(cube_id) or sc.find('block', exclude=(chest, lid_id))
        if cube_now is None:
            return s.fail('perception')

        if chest.kind == 'tray':
            dest_cube = place_in(chest, cube_now, floor=0.004)
        else:
            # Place at center, slightly above table
            dest_cube = place_at(chest.center, z=0.004)
            
        held_cube, why = pick_for(r, cube_now, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- 4. Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # When open, the lid might change its classification to 'block'
        lid_now = sc.get(lid_id)
        if lid_now is None:
            # Search for the part nearest to the expected open position
            lid_now = sc.find('block', near=get_arc_pos(theta_open), within=0.1)
        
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
        ok, worst = r.follow(lambda u: at_close(u)[0], lambda u: at_close(u)[1], T=5.0, w_rot=0.5)
        s.note(followed=ok, worst_mm=1000 * worst)
        
        let_go(r, held_knob_close)
        r.home()

    return None

