from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a chest lid via its knob, put a cube inside, and close the lid.

    Engineering Strategy:
    1. Perceive the chest lid and the cube.
    2. Calculate the hinge position and the lid's reference point.
    3. Define 'Places' for the lid at both shut and open positions.
    4. To ensure the grasp for opening is reachable throughout the arc,
       use pick_for with the 'open' Place as the constraint.
    5. Open the lid using reorient about the hinge.
    6. Place the cube inside the chest's interior.
    7. Close the lid by picking it and reorienting back to the 'shut' Place.
    """

    # --- Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
            
        # Chest axis: front to back. Front faces the robot.
        # Radial vector is a good approximation for the depth axis.
        u_depth = radial(lid.center)
        az_depth = np.arctan2(u_depth[1], u_depth[0])
        
        # Lid length is the depth of the chest. 
        # Knob is 1 cm from the front edge. Hinge is the back edge.
        dist_knob_to_hinge = lid.length - 0.01
        # The hinge is at the top edge of the chest walls (plate_top).
        p_hinge = np.r_[lid.center + dist_knob_to_hinge * u_depth, lid.plate_top]
        
        # Reference point (center of plate's underside) for the lid's Place.
        # P_ref(0) is the shut position.
        p_ref_shut = p_hinge - (lid.length / 2.0) * np.r_[u_depth, 0]
        
        # Define the target opening angle (60 degrees).
        alpha = np.radians(60)
        
        # P_ref(alpha) is the reference point when the lid is open.
        # Rotation about the hinge axis (u_depth x z_axis).
        p_ref_open = p_hinge - (lid.length / 2.0) * (np.cos(alpha) * np.r_[u_depth, 0] + np.sin(alpha) * np.r_[0, 0, 1])

    # --- Open the Lid ---
    with step(r, 'open_lid') as s:
        # Create a Place for the open position to constrain pick_for's grasp search.
        # This ensures the arm can reach the end of the opening arc.
        place_open = place_at(
            p_ref_open[:2], 
            z=p_ref_open[2], 
            hover=p_ref_open[2] + 0.05, 
            orient=('axis', az_depth)
        )
        
        held_lid, why = pick_for(r, lid, place_open)
        if held_lid is None:
            return s.fail(why)
        
        # Rotate the lid about the hinge.
        # angle=alpha moves the knob from vertical (0) to alpha.
        why = reorient(r, held_lid, angle=alpha, pivot=p_hinge)
        if why:
            return s.fail(why)
            
        let_go(r, held_lid)

    # --- Put Cube inside Chest ---
    with step(r, 'place_cube') as s:
        # Chest interior center is the same xy as p_ref_shut.
        chest_interior_xy = p_ref_shut[:2]
        
        # Place the cube on the interior floor (~4mm).
        # High hover ensures the arm clears the open lid.
        dest_cube = place_at(chest_interior_xy, z=0.004, hover=0.12)
            
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Close the Lid ---
    with step(r, 'close_lid') as s:
        # Refresh look to find the lid in its open position.
        sc_final = see(r)
        lid_open = sc_final.get(lid)
        if lid_open is None:
            lid_open = sc_final.find('lid')
            if lid_open is None:
                return s.fail('perception')
            
        # Create a Place for the shut position to constrain the closing grasp.
        place_shut = place_at(
            p_ref_shut[:2], 
            z=p_ref_shut[2], 
            hover=p_ref_shut[2] + 0.05, 
            orient=('axis', az_depth)
        )
        
        held_lid_open, why = pick_for(r, lid_open, place_shut)
        if held_lid_open is None:
            return s.fail(why)
        
        # Rotate back to 0 degrees (shut).
        why = reorient(r, held_lid_open, angle=0, pivot=p_hinge)
        if why:
            return s.fail(why)
            
        let_go(r, held_lid_open)

    return None

