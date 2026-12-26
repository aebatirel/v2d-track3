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
        
        lid_id = lid.id
        # The chest's front faces the robot. The hinge is at the back top edge.
        # The knob (lid.center) is 1 cm from the front edge.
        # We assume the vector from the base to the chest is the direction of the hinge.
        u_hinge = radial(lid.center)
        R = lid.length - 0.01  # distance from knob axis to hinge
        p_hinge_xy = lid.center + R * u_hinge
        z_hinge = lid.knob.base_top
        
        p_knob_shut_xy = lid.center
        p_knob_shut_z = lid.top
        
        # Calculate open position (~100 degrees)
        theta_open = np.radians(100)
        p_open_xy = p_hinge_xy + R * np.cos(theta_open) * u_hinge
        p_open_z = z_hinge + R * np.sin(theta_open) + (p_knob_shut_z - z_hinge)
        p_open = np.r_[p_open_xy, p_open_z]

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Use a simple Place at the current knob position to find a grasp.
        # Since the knob is a ball, a top-down grasp is generally valid for the arc.
        grasp_place = place_at(p_knob_shut_xy, z=p_knob_shut_z, hover=p_knob_shut_z + 0.05)
        held_lid, why = pick_for(r, lid, grasp_place, at='top')
        if held_lid is None:
            return s.fail(why)
        
        # Move in an arc to the open position. 
        # We use R=None to allow the robot to find a comfortable joint configuration.
        # To avoid 'unreachable' in a single long move, we use an intermediate point.
        theta_mid = np.radians(45)
        p_mid_xy = p_hinge_xy + R * np.cos(theta_mid) * u_hinge
        p_mid_z = z_hinge + R * np.sin(theta_mid) + (p_knob_shut_z - z_hinge)
        p_mid = np.r_[p_mid_xy, p_mid_z]

        r.move_line(p_mid, R=None, T=1.0)
        r.move_line(p_open, R=None, T=1.0)
        
        let_go(r, held_lid)
        s.note(lid_opened=True)

    # --- Phase 3: Place the Cube ---
    with step(r, 'place_cube') as s:
        # Refresh scene to find the open chest (should be a 'tray')
        sc = see(r)
        chest = sc.find('tray')
        # Find the cube again; it might have moved slightly.
        # Exclude the lid if it's now seen as a 'block'.
        cube = sc.find('block', exclude=[p for p in sc.parts if p.id == lid_id])
        
        if cube is None:
            return s.fail('perception')
        
        if chest is not None:
            # Use library helper for inserting into a tray
            dest = place_in(chest, cube, floor=0.004)
        else:
            # Fallback: place at the calculated interior center of the chest
            # The interior is roughly centered between the front and the hinge.
            chest_center_xy = (p_knob_shut_xy + p_hinge_xy) / 2
            dest = place_at(chest_center_xy, z=0.004)
        
        held_cube, why = pick_for(r, cube, dest)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest)
        if why:
            return s.fail(why)

    # --- Phase 4: Close the Lid ---
    with step(r, 'close_lid') as s:
        # Refresh scene to find the lid. It is likely now a 'block' (seen from side).
        sc = see(r)
        lid_now = sc.get(lid_id)
        if lid_now is None:
            return s.fail('perception')
        
        # We need to grasp the knob at its open position.
        # We use the previously calculated p_open.
        close_grasp_place = place_at(p_open_xy, z=p_open_z, hover=p_open_z + 0.05)
        held_lid, why = pick_for(r, lid_now, close_grasp_place, at='top')
        if held_lid is None:
            return s.fail(why)
        
        # Move back in an arc to the shut position.
        r.move_line(p_mid, R=None, T=1.0)
        r.move_line(np.r_[p_knob_shut_xy, p_knob_shut_z], R=None, T=1.0)
        
        let_go(r, held_lid)
        
    return None

