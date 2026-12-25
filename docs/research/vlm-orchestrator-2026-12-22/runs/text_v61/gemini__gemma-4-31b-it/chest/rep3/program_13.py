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

    # --- Lid Geometry Calculation ---
    # Lid.center is the knob center XY.
    knob_xy_shut = lid.center
    
    # Lid's depth (front-to-back) is stored as 'width' because it's the smaller dimension.
    # The chest is 5.8-6.6 cm deep, lid overhangs 3mm.
    lid_depth = lid.width
    # Knob is 1 cm from the front edge. Hinge is at the back.
    L = lid_depth - 0.01 
    
    # The chest faces the base, so the direction to the hinge is roughly the direction from the base.
    u_back = knob_xy_shut / np.linalg.norm(knob_xy_shut)
    hinge_xy = knob_xy_shut + L * u_back
    
    # Reference height of the lid plate (base of the knob)
    z_plate = lid.knob.base_top if lid.knob else 0.04
    # height of knob center above the plate
    h_knob = (lid.knob.radius + 0.0065) if lid.knob else 0.015

    # --- Phase 1: Open the Lid ---
    with step(r, 'open_lid') as s:
        # We pick the knob at its shut position.
        # Use a minimal hover to avoid 'unreachable' issues during pick_for.
        dest_knob_shut = place_at(knob_xy_shut, z=0, hover=0.05)
        held, why = pick_for(r, lid, dest_knob_shut)
        if held is None:
            return s.fail(why)

        # The knob is a smooth ball; the gripper orientation stays constant.
        R_grip = topdown_R(held.plan.az)

        # Move in an arc from theta=0 (shut) to theta=110 deg (open).
        # Pos(theta) = Hinge_xy + (-L*cos(theta)*u_back, 0) + (z_plate + L*sin(theta) + h_knob*cos(theta))*k
        angles = [0.0, np.pi/4, np.pi/2, 1.9] # 1.9 rad ~ 108 degrees
        for theta in angles:
            target_pos = np.r_[hinge_xy - L * np.cos(theta) * u_back, 
                                z_plate + L * np.sin(theta) + h_knob * np.cos(theta)]
            r.move_line(target_pos, R_grip, T=1.2)

        # Release the knob using let_go to avoid the complex 'put' trajectory.
        r.let_go()

    # --- Phase 2: Put Cube in Chest ---
    with step(r, 'put_cube') as s:
        sc = see(r)
        chest = sc.find('tray')
        cube = sc.find('block')
        if cube is None:
            return s.fail('perception')

        if chest is not None:
            # If detected as a tray, the library helper is the most robust.
            dest_cube = place_in(chest, cube, floor=0.004)
        else:
            # Fallback: the center of the chest is approx 3cm behind the front edge.
            # Knob is 1cm from front, so chest center is ~2cm behind the knob.
            center_xy = knob_xy_shut + 0.02 * u_back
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
        # Current estimated position of the knob when open (theta=1.9).
        theta_open = 1.9
        knob_xy_open = hinge_xy - L * np.cos(theta_open) * u_back
        z_knob_open = z_plate + L * np.sin(theta_open) + h_knob * np.cos(theta_open)
        
        # Find the lid part again.
        lid_now = sc.find('lid', near=knob_xy_open, within=0.1)
        if lid_now is None:
            lid_now = sc.find('lid')
            if lid_now is None:
                return s.fail('perception')

        # Pick the open knob. Use a low hover to prevent unreachability.
        dest_knob_open = place_at(knob_xy_open, z=z_knob_open, hover=z_knob_open + 0.02)
        held, why = pick_for(r, lid_now, dest_knob_open)
        if held is None:
            return s.fail(why)

        R_grip = topdown_R(held.plan.az)

        # Move in an arc back from theta=1.9 to theta=0.
        angles = [1.9, np.pi/2, np.pi/4, 0.0]
        for theta in angles:
            target_pos = np.r_[hinge_xy - L * np.cos(theta) * u_back, 
                                z_plate + L * np.sin(theta) + h_knob * np.cos(theta)]
            r.move_line(target_pos, R_grip, T=1.2)

        # Release the knob.
        r.let_go()

    return None
