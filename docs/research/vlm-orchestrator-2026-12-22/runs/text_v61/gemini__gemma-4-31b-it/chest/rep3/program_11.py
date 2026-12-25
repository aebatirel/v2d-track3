from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the hinged lid by its knob.
    2. Put the cube into the chest.
    3. Swing the lid shut.
    """

    # --- Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')

    # --- Lid Geometry Setup ---
    # Lid.center is the knob center XY.
    knob_xy_shut = lid.center
    # Lid.width is the depth of the chest.
    # Distance from knob to hinge: Lid is approx 6cm deep, knob is 1cm from front.
    L = lid.width - 0.01 
    # Find the direction towards the back of the chest.
    # The chest faces the base, so 'back' is the direction increasing distance from the base.
    norm = lid.normal
    u_back = norm if np.linalg.norm(knob_xy_shut + norm) > np.linalg.norm(knob_xy_shut - norm) else -norm
    
    hinge_xy = knob_xy_shut + L * u_back
    z_plate = lid.knob.base_top if lid.knob else 0.04
    # distance from plate to knob center
    h_knob = (lid.knob.radius + 0.0065) if lid.knob else 0.015

    # --- Phase 1: Open the Lid ---
    with step(r, 'open_lid') as s:
        # We target the knob's current position to pick it.
        dest_knob = place_at(knob_xy_shut, z=0)
        held, why = pick_for(r, lid, dest_knob)
        if held is None:
            return s.fail(why)

        # The knob is a smooth ball; keep the gripper orientation constant.
        R_grip = topdown_R(held.plan.az)

        # Move in an arc from theta=0 (shut) to theta=pi/2 (open).
        # Pos(theta) = Hinge_xy - L*cos(theta)*u_back + (z_plate + L*sin(theta) + h_knob*cos(theta))*k
        angles = [0.0, np.pi/4, np.pi/2]
        for theta in angles:
            target_pos = np.r_[hinge_xy - L * np.cos(theta) * u_back, 
                                z_plate + L * np.sin(theta) + h_knob * np.cos(theta)]
            r.move_line(target_pos, R_grip, T=1.5)

        # Release the knob.
        curr_pos = held.where(r)
        put_place = place_at(curr_pos[:2], z=curr_pos[2])
        why_put = put(r, held, put_place)
        if why_put:
            return s.fail(why_put)

    # --- Phase 2: Put Cube in Chest ---
    with step(r, 'put_cube') as s:
        sc = see(r)
        chest = sc.find('tray')
        cube = sc.find('block')
        if cube is None:
            return s.fail('perception')

        if chest is not None:
            # If detected as a tray, use the high-level helper.
            dest_cube = place_in(chest, cube, floor=0.004)
        else:
            # Otherwise, place it near the center of the chest.
            # Chest center is roughly knob_xy + (lid.width/2 - 0.01)*u_back.
            center_xy = knob_xy_shut + (lid.width / 2.0 - 0.01) * u_back
            dest_cube = place_at(center_xy, z=0.004)
        
        held, why = pick_for(r, cube, dest_cube)
        if held is None:
            return s.fail(why)

        why_put = put(r, held, dest_cube)
        if why_put:
            return s.fail(why_put)

    # --- Phase 3: Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # The lid is open, its knob is at theta=pi/2.
        knob_xy_open = hinge_xy # because cos(pi/2) = 0
        z_knob_open = z_plate + L # because sin(pi/2)=1, cos(pi/2)=0
        
        # Find the part nearest to the open knob position.
        lid_now = sc.find('lid', near=knob_xy_open, within=0.1)
        if lid_now is None:
            # Fallback: any part near the open position.
            all_parts = sc.all()
            if all_parts:
                lid_now = min(all_parts, key=lambda p: np.linalg.norm(p.center - knob_xy_open))
            else:
                return s.fail('perception')

        # Pick the open knob.
        dest_knob_open = place_at(knob_xy_open, z=z_knob_open - 0.02)
        held, why = pick_for(r, lid_now, dest_knob_open)
        if held is None:
            return s.fail(why)

        R_grip = topdown_R(held.plan.az)

        # Move in an arc back from theta=pi/2 to theta=0.
        angles = [np.pi/2, np.pi/4, 0.0]
        for theta in angles:
            target_pos = np.r_[hinge_xy - L * np.cos(theta) * u_back, 
                                z_plate + L * np.sin(theta) + h_knob * np.cos(theta)]
            r.move_line(target_pos, R_grip, T=1.5)

        # Release the knob.
        curr_pos = held.where(r)
        put_place = place_at(curr_pos[:2], z=curr_pos[2])
        why_put = put(r, held, put_place)
        if why_put:
            return s.fail(why_put)

    return None

