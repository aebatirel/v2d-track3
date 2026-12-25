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
    # lid.center is the knob center XY.
    knob_xy_shut = lid.center
    
    # Lid depth (front-to-back) is stored as 'width'.
    # Lid depth is roughly 6 cm. Knob is 1 cm from front edge.
    lid_depth = lid.width
    L = lid_depth - 0.01  # Distance from knob to hinge
    
    # The chest faces the base, so direction from base to lid is roughly the direction to the hinge.
    u_back = knob_xy_shut / np.linalg.norm(knob_xy_shut)
    hinge_xy = knob_xy_shut + L * u_back
    
    # Heights
    z_plate = lid.knob.base_top if lid.knob else 0.04
    h_knob = (lid.knob.radius + 0.0065) if lid.knob else 0.015
    z_knob_shut = z_plate + h_knob

    # --- Phase 1: Open the Lid ---
    with step(r, 'open_lid') as s:
        # We use a Place at the knob's location as a dummy to get a knob-grasp.
        dest_knob_shut = place_at(knob_xy_shut, z=z_knob_shut, hover=z_knob_shut + 0.05)
        held, why = pick_for(r, lid, dest_knob_shut)
        if held is None:
            return s.fail(why)

        # Gripper orientation stays constant during the arc as the knob is a smooth ball.
        R_grip = topdown_R(held.plan.az)

        # Move in an arc from theta=0 (shut) to theta=110 deg (open).
        # X = Hinge_xy - (L*cos(theta) + h_knob*sin(theta)) * u_back
        # Z = z_plate + L*sin(theta) + h_knob*cos(theta)
        theta_open = 1.92 # approx 110 degrees
        angles = [0.0, np.pi/4, np.pi/2, theta_open]
        for theta in angles:
            target_pos = np.r_[hinge_xy - (L * np.cos(theta) + h_knob * np.sin(theta)) * u_back, 
                                z_plate + L * np.sin(theta) + h_knob * np.cos(theta)]
            r.move_line(target_pos, R_grip, T=1.2)

        let_go(r, held)

    # --- Phase 2: Put Cube in Chest ---
    with step(r, 'put_cube') as s:
        sc = see(r)
        chest = sc.find('tray')
        cube = sc.find('block')
        if cube is None:
            return s.fail('perception')

        if chest is not None:
            # Standard library helper for containers.
            dest_cube = place_in(chest, cube, floor=0.004)
        else:
            # Fallback: target the area behind the front edge.
            center_xy = knob_xy_shut + 0.03 * u_back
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
        # Estimate current position of the knob when open.
        theta_open = 1.92
        knob_xy_open = hinge_xy - (L * np.cos(theta_open) + h_knob * np.sin(theta_open)) * u_back
        z_knob_open = z_plate + L * np.sin(theta_open) + h_knob * np.cos(theta_open)
        
        lid_now = sc.find('lid')
        if lid_now is None:
            return s.fail('perception')

        # Pick the open knob.
        dest_knob_open = place_at(knob_xy_open, z=z_knob_open, hover=z_knob_open + 0.05)
        held, why = pick_for(r, lid_now, dest_knob_open)
        if held is None:
            return s.fail(why)

        R_grip = topdown_R(held.plan.az)

        # Move in an arc back from theta=1.92 to theta=0.
        angles = [theta_open, np.pi/2, np.pi/4, 0.0]
        for theta in angles:
            target_pos = np.r_[hinge_xy - (L * np.cos(theta) + h_knob * np.sin(theta)) * u_back, 
                                z_plate + L * np.sin(theta) + h_knob * np.cos(theta)]
            r.move_line(target_pos, R_grip, T=1.2)

        let_go(r, held)

    return None
