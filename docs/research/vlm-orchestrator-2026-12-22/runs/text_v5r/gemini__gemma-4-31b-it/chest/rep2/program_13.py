from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a chest lid via its knob, put a cube inside, and close the lid.
    
    Engineering Strategy:
    1. Perception: Identify the lid and the cube.
    2. Calculate Hinge:
       - The chest is rectangular, fixed to the table, front facing the arm.
       - The lid is a 'lid' part. Its long axis (length) is the chest's width.
       - Its 'normal' is the depth axis. We ensure u_depth points front-to-back.
       - The hinge is at the back top edge.
    3. Open the Lid:
       - Pick the knob.
       - Use 'reorient' to swing the lid open. We use a pivot at the hinge.
       - Angle < 0 swings the knob away from the base.
    4. Place Cube:
       - Pick the cube and place it in the chest. Use high hover to clear the lid.
    5. Close the Lid:
       - Look again to update the open lid's position.
       - Pick the knob and swing it back to 0 degrees.
    """

    # --- Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
            
        # Chest front faces the arm. u_depth should point from front to back.
        # The radial vector from the base to the chest center is a good approximation for the depth axis.
        u_depth = lid.normal if np.dot(lid.normal, radial(lid.center)) > 0 else -lid.normal
        
        # Hinge is at the back top edge.
        # The distance from the lid's center to the back edge is lid.width / 2.
        p_hinge_xy = lid.center + (lid.width / 2.0) * u_depth
        p_hinge_xyz = np.r_[p_hinge_xy, lid.knob.base_top]
        
        # Destination for the cube is the center of the chest interior.
        chest_interior_xy = lid.center

    # --- Open the Lid ---
    with step(r, 'open_lid') as s:
        # Grasp the knob. 
        # Use a hover height clearly above the knob top to avoid ValueErrors.
        z_knob = lid.knob.top
        place_for_pick = place_at(lid.knob.center, z=z_knob, hover=z_knob + 0.05)
        
        held_lid, why = pick_for(r, lid, place_for_pick)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open.
        # We use a moderate angle (approx 60 degrees) to ensure it's clear for the cube.
        # angle < 0 turns the part's top (the knob) away from the base.
        alpha_open = -np.radians(60) 
        
        # Adding the lid as a clearance obstacle to prevent the hand from clipping the chest.
        why = reorient(r, held_lid, angle=alpha_open, pivot=p_hinge_xyz, 
                       clear=[(lid.center, lid.radius, lid.top)])
        if why:
            return s.fail(why)
            
        let_go(r, held_lid)

    # --- Put Cube inside Chest ---
    with step(r, 'place_cube') as s:
        # Use a very high hover to ensure we don't collide with the open lid.
        # floor=0.004 refers to the 4mm thick floor.
        dest_cube = place_at(chest_interior_xy, z=0.004, hover=0.20)
            
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Close the Lid ---
    with step(r, 'close_lid') as s:
        # Look again to update the position of the open lid and its knob.
        sc_final = see(r)
        lid_open = sc_final.get(lid)
        if lid_open is None:
            lid_open = sc_final.find('lid')
            if lid_open is None:
                return s.fail('perception')
            
        # Pick the knob at its current elevated position.
        z_knob_open = lid_open.knob.top
        place_for_pick_open = place_at(lid_open.knob.center, z=z_knob_open, hover=z_knob_open + 0.05)
        
        held_lid_close, why = pick_for(r, lid_open, place_for_pick_open)
        if held_lid_close is None:
            return s.fail(why)
        
        # Swing the lid back to 0 degrees (flat).
        why = reorient(r, held_lid_close, angle=0.0, pivot=p_hinge_xyz, 
                       clear=[(lid_open.center, lid_open.radius, lid_open.top)])
        if why:
            return s.fail(why)
            
        let_go(r, held_lid_close)

    return None
