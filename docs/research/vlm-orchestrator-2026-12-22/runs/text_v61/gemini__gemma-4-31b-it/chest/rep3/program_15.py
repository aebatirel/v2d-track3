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

    # --- Lid Geometry ---
    # Lid's 'center' is the knob XY.
    knob_xy_shut = lid.center
    
    # Chest faces base. u_back is the direction from base to chest.
    u_back = knob_xy_shut / np.linalg.norm(knob_xy_shut)
    
    # Lid width is the front-to-back dimension (~6 cm). 
    # Knob is 1 cm from front edge.
    lid_depth = lid.width
    L = lid_depth - 0.01  # Distance from knob to hinge
    
    # Hinge location
    hinge_xy = knob_xy_shut + L * u_back
    
    # Heights
    z_plate = lid.knob.base_top if lid.knob else 0.04
    h_knob = (lid.knob.radius + 0.0065) if lid.knob else 0.015
    z_knob_shut = z_plate + h_knob

    # --- Phase 1: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Target the knob to get a knob-grasp.
        dest_knob_shut = place_at(knob_xy_shut, z=z_knob_shut, hover=z_knob_shut + 0.05)
        held, why = pick_for(r, lid, dest_knob_shut)
        if held is None:
            return s.fail(why)

        # Gripper orientation stays constant as the knob is a smooth ball.
        R_grip = topdown_R(held.plan.az)

        # Move in an arc from 0 to ~110 degrees.
        theta_open = 1.92 
        angles = [0.0, np.pi/4, np.pi/2, theta_open]
        for theta in angles:
            target_pos = np.r_[hinge_xy - (L * np.cos(theta) + h_knob * np.sin(theta)) * u_back, 
                                z_plate + L * np.sin(theta) + h_knob * np.cos(theta)]
            r.move_line(target_pos, R_grip, T=1.2)

        let_go(r, held)

    # --- Phase 2: Put Cube in Chest ---
    with step(r, 'put_cube') as s:
        sc = see(r)
        cube = sc.find('block')
        if cube is None:
            return s.fail('perception')

        # To avoid 'occupied' error by the open lid, we place the cube 
        # towards the front of the chest, away from the hinge.
        # Knob is 1 cm from front; place cube 3 cm from front.
        front_edge_xy = knob_xy_shut - 0.01 * u_back
        cube_target_xy = front_edge_xy + 0.03 * u_back
        
        # Use place_at instead of place_in to have better control over XY 
        # and avoid collision detections with the projected open lid.
        dest_cube = place_at(cube_target_xy, z=0.004, hover=0.06)
        
        held, why = pick_for(r, cube, dest_cube)
        if held is None:
            return s.fail(why)

        why_put = put(r, held, dest_cube)
        if why_put:
            return s.fail(why_put)

    # --- Phase 3: Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        lid_now = sc.find('lid')
        if lid_now is None:
            return s.fail('perception')

        # Current knob position when open (estimate based on arc).
        theta_open = 1.92
        knob_xy_open = hinge_xy - (L * np.cos(theta_open) + h_knob * np.sin(theta_open)) * u_back
        z_knob_open = z_plate + L * np.sin(theta_open) + h_knob * np.cos(theta_open)
        
        dest_knob_open = place_at(knob_xy_open, z=z_knob_open, hover=z_knob_open + 0.05)
        held, why = pick_for(r, lid_now, dest_knob_open)
        if held is None:
            return s.fail(why)

        R_grip = topdown_R(held.plan.az)

        # Move in an arc back from 110 degrees to 0.
        angles = [theta_open, np.pi/2, np.pi/4, 0.0]
        for theta in angles:
            target_pos = np.r_[hinge_xy - (L * np.cos(theta) + h_knob * np.sin(theta)) * u_back, 
                                z_plate + L * np.sin(theta) + h_knob * np.cos(theta)]
            r.move_line(target_pos, R_grip, T=1.2)

        let_go(r, held)

    return None

