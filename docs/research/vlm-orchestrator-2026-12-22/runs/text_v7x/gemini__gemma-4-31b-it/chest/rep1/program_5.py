from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the hinged lid of the chest by its knob.
    2. Place the cube into the chest.
    3. Close the lid.
    """

    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')
        
        # The chest's front faces the robot. The hinge is at the back top edge.
        # The knob (lid.center) is 1 cm from the front edge.
        # R is the distance from the knob to the hinge.
        v_back = radial(lid.center)
        R = lid.length - 0.01
        p_hinge_xy = lid.center + R * v_back
        z_hinge = lid.knob.base_top
        knob_offset_z = lid.top - z_hinge
        
        p_knob_shut_xy = lid.center
        p_knob_shut_z = lid.top

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Use a Place at the knob's current position to obtain a reachable top-down grasp.
        # We set a low hover to avoid 'unreachable' errors in pick_for's path check.
        grasp_place = place_at(p_knob_shut_xy, z=p_knob_shut_z, hover=p_knob_shut_z + 0.02)
        held_lid, why = pick_for(r, lid, grasp_place, at='top')
        if held_lid is None:
            return s.fail(why)
        
        # Open the lid in an arc to ~100 degrees.
        theta_open = np.radians(100)
        p_open_xy = p_hinge_xy - np.cos(theta_open) * R * v_back
        p_open_z = z_hinge + np.sin(theta_open) * R + knob_offset_z
        p_open = np.r_[p_open_xy, p_open_z]
        
        # Intermediate point to clear the rim (45 degrees)
        theta_mid = np.radians(45)
        p_mid_xy = p_hinge_xy - np.cos(theta_mid) * R * v_back
        p_mid_z = z_hinge + np.sin(theta_mid) * R + knob_offset_z
        p_mid = np.r_[p_mid_xy, p_mid_z]

        # Move the lid in the arc
        r.move_line(p_mid, held_lid.R(), T=1.0)
        r.move_line(p_open, held_lid.R(), T=1.0)
        
        let_go(r, held_lid)
        s.note(lid_opened=True)

    # --- Phase 3: Place the Cube ---
    with step(r, 'place_cube') as s:
        # Refresh scene to find the open chest (tray)
        sc = see(r)
        chest = sc.find('tray')
        cube = sc.find('block')
        if cube is None:
            return s.fail('perception')
        
        if chest is not None:
            # Use library helper for inserting into a tray
            dest = place_in(chest, cube, floor=0.004)
        else:
            # Fallback: place at the calculated interior center of the chest
            # Front is roughly lid.center - 0.01 * v_back. 
            # Center is approx 3cm from front.
            chest_center_xy = lid.center + (0.03 - 0.01) * v_back
            dest = place_at(chest_center_xy, z=0.004)
        
        held_cube, why = pick_for(r, cube, dest)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest)
        if why:
            return s.fail(why)

    # --- Phase 4: Close the Lid ---
    with step(r, 'close_lid') as s:
        # Refresh scene to find the lid in its open position
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Grasp the knob at its current open position.
        # Use the coordinates calculated in Phase 2.
        close_grasp_place = place_at(p_open_xy, z=p_open_z, hover=p_open_z + 0.02)
        held_lid, why = pick_for(r, lid, close_grasp_place, at='top')
        if held_lid is None:
            return s.fail(why)
        
        # Move back in an arc to the shut position.
        r.move_line(p_mid, held_lid.R(), T=1.0)
        r.move_line(np.r_[p_knob_shut_xy, p_knob_shut_z], held_lid.R(), T=1.0)
        
        let_go(r, held_lid)
        
    return None
