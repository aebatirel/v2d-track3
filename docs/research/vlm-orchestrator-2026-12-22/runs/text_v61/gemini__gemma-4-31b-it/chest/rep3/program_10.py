from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the hinged lid by its knob.
    2. Put the cube that lies on the table into the chest.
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
    # lid.center is the knob's XY center.
    # The knob is 1 cm from the front edge. 
    # The lid is 'width' deep (depth of chest).
    # Distance from knob to hinge is lid.width - 0.01.
    knob_xy_shut = lid.center
    L = lid.width - 0.01
    norm = lid.normal
    
    # Hinge is at the back (farthest from the base).
    cand1 = knob_xy_shut + norm * L
    cand2 = knob_xy_shut - norm * L
    hinge_xy = cand1 if np.linalg.norm(cand1) > np.linalg.norm(cand2) else cand2
    
    # Vector from hinge to knob when shut.
    radius_vec = knob_xy_shut - hinge_xy
    
    # Reference height of the plate.
    z_plate = lid.knob.base_top if lid.knob else 0.04
    # Z height of the knob center when shut.
    z_knob_center_shut = lid.top - (lid.knob.radius if lid.knob else 0.009)

    # --- Phase 1: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Pick the knob.
        dest_knob = place_at(knob_xy_shut, z=0)
        held, why = pick_for(r, lid, dest_knob)
        if held is None:
            return s.fail(why)

        # The knob is a smooth ball; keep the gripper orientation constant.
        R_grip = topdown_R(held.plan.az)

        # Move in an arc from theta=0 (shut) to theta=pi/2 (open).
        # XY(theta) = hinge_xy + radius_vec * cos(theta)
        # Z(theta) = z_plate + L * sin(theta) + (z_knob_center_shut - z_plate)
        # Note: z_knob_center_shut - z_plate is the offset of the knob center above the plate.
        knob_offset_z = z_knob_center_shut - z_plate
        
        angles = [0.0, np.pi/4, np.pi/2]
        for theta in angles:
            target_pos = np.r_[hinge_xy + radius_vec * np.cos(theta), 
                                z_plate + L * np.sin(theta) + knob_offset_z]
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
        # Chest might be seen as 'tray' or as multiple 'wall' parts.
        chest = sc.find('tray')
        cube = sc.find('block')
        
        if chest is not None:
            # Standard place_in if a tray is detected.
            dest_cube = place_in(chest, cube, floor=0.004)
        else:
            # Fallback: place the cube at the shut knob's position (inside the chest).
            # The cube is small enough that this target is safe.
            dest_cube = place_at(knob_xy_shut, z=0.004)
        
        if cube is None:
            return s.fail('perception')

        held, why = pick_for(r, cube, dest_cube)
        if held is None:
            return s.fail(why)

        why_put = put(r, held, dest_cube)
        if why_put:
            return s.fail(why_put)

    # --- Phase 3: Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # The open lid might be identified as a different part.
        # Find the part nearest to the expected open knob position.
        knob_xy_open = hinge_xy + radius_vec * np.cos(np.pi/2)
        z_knob_open = z_plate + L * np.sin(np.pi/2) + knob_offset_z
        
        lid_now = sc.find('lid', near=knob_xy_open, within=0.1)
        if lid_now is None:
            blocks = sc.all(kind='block')
            if blocks:
                lid_now = min(blocks, key=lambda b: np.linalg.norm(b.center - knob_xy_open))
            else:
                return s.fail('perception')

        # Pick the open knob.
        dest_knob_open = place_at(knob_xy_open, z=0)
        held, why = pick_for(r, lid_now, dest_knob_open)
        if held is None:
            return s.fail(why)

        R_grip = topdown_R(held.plan.az)

        # Move in an arc back from theta=pi/2 to theta=0.
        angles = [np.pi/2, np.pi/4, 0.0]
        for theta in angles:
            target_pos = np.r_[hinge_xy + radius_vec * np.cos(theta), 
                                z_plate + L * np.sin(theta) + knob_offset_z]
            r.move_line(target_pos, R_grip, T=1.5)

        # Release the knob.
        curr_pos = held.where(r)
        put_place = place_at(curr_pos[:2], z=curr_pos[2])
        why_put = put(r, held, put_place)
        if why_put:
            return s.fail(why_put)

    return None

