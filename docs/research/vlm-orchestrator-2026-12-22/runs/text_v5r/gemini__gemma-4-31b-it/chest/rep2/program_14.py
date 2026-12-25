from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a chest lid via its knob, put a cube inside, and close the lid.
    
    Engineering Strategy:
    1. Perception: Identify the lid and the cube. The chest is the part the lid is on.
    2. Opening: Grasp the knob and swing the lid open (negative angle moves it away from base).
    3. Placing: Use place_in for the cube into the chest (which matches 'tray' characteristics).
    4. Closing: Grasp the knob again at its new position and swing it back to 0 degrees.
    """

    # --- Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        chest = sc.find('tray')
        
        if lid is None or cube is None:
            return s.fail('perception')
            
        # If chest not found as tray, it should be the part the lid is on
        if chest is None and lid.on is not None:
            chest = lid.on
        
        if chest is None:
            return s.fail('perception')

        # Determine hinge position: back top edge of the lid
        # The lid's normal is the depth axis (across the width)
        # Chest front faces the arm base, so normal should point front-to-back
        u_depth = lid.normal if np.dot(lid.normal, radial(lid.center)) > 0 else -lid.normal
        p_hinge_xy = lid.center + (lid.width / 2.0) * u_depth
        # Hinge is at the top of the lid plate
        p_hinge_xyz = np.r_[p_hinge_xy, lid.knob.base_top]

    # --- Open the Lid ---
    with step(r, 'open_lid') as s:
        # To avoid 'unreachable' failures in pick_for, we provide a simple, 
        # reachable dummy place. pick_for for 'lid' automatically grasps the knob.
        dummy_place = place_at(lid.center, z=0.04, hover=0.08)
        
        held_lid, why = pick_for(r, lid, dummy_place)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open. Negative angle moves the knob away from the base.
        # -60 degrees is usually sufficient to clear the opening for the cube.
        alpha_open = -np.radians(60) 
        
        # Pivot at the hinge. Clear the chest's top to avoid collisions.
        why = reorient(r, held_lid, angle=alpha_open, pivot=p_hinge_xyz, 
                       clear=[(chest.center, chest.radius, chest.top)])
        if why:
            return s.fail(why)
            
        let_go(r, held_lid)

    # --- Put Cube inside Chest ---
    with step(r, 'place_cube') as s:
        # Use place_in for the tray-like chest.
        # Chest floor is 4mm thick.
        # Hover is set high to ensure we don't hit the open lid.
        dest_cube = place_in(chest, cube, floor=0.004, hover=0.15)
            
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
            
        # Grasp the knob at its current elevated position.
        # Use a dummy place that is likely reachable.
        dummy_place_close = place_at(lid_open.center, z=0.04, hover=0.08)
        
        held_lid_close, why = pick_for(r, lid_open, dummy_place_close)
        if held_lid_close is None:
            return s.fail(why)
        
        # Swing the lid back to 0 degrees (flat).
        why = reorient(r, held_lid_close, angle=0.0, pivot=p_hinge_xyz, 
                       clear=[(chest.center, chest.radius, chest.top)])
        if why:
            return s.fail(why)
            
        let_go(r, held_lid_close)

    return None
