from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a chest lid via its knob, put a cube inside, and close the lid.
    
    Engineering Strategy:
    1. Perception: Identify the lid and the cube. The chest is identified as a 'tray' 
       or the part the lid is standing on.
    2. Opening: Grasp the lid's knob and swing it open by rotating around the hinge 
       (the back edge of the chest).
    3. Placing: Use place_in to put the cube into the chest.
    4. Closing: Grasp the knob again and swing the lid back to the shut position.
    """

    # --- Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        chest = sc.find('tray')
        
        if lid is None or cube is None:
            return s.fail('perception')
            
        # If chest is not found as 'tray', it is the part the lid is on
        if chest is None:
            if lid.on is not None:
                chest = lid.on
            else:
                return s.fail('perception')

        # Hinge Logic:
        # The chest faces the arm. The hinge is the back top edge of the chest.
        # The lid's normal (short axis) is the depth axis.
        # u_depth points from the front of the chest to the back.
        u_depth = lid.normal if np.dot(lid.normal, radial(lid.center)) > 0 else -lid.normal
        
        # Lid depth is approx 6.4 cm. Knob is 1 cm from the front edge.
        # Distance from knob center (lid.center) to hinge (back edge) is ~5.4 cm.
        dist_knob_to_hinge = 0.054 
        p_hinge_xy = lid.center + dist_knob_to_hinge * u_depth
        # The hinge axis is at the height of the lid plate
        p_hinge_xyz = np.r_[p_hinge_xy, lid.knob.base_top]

    # --- Open the Lid ---
    with step(r, 'open_lid') as s:
        # dummy_place for pick_for to ensure reachability.
        dummy_place = place_at(lid.center, z=0.04, hover=0.08)
        
        held_lid, why = pick_for(r, lid, dummy_place)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open. A negative angle in reorient moves the part's top 
        # (the knob) away from the base, which corresponds to swinging it back.
        # -90 degrees (pi/2) should be sufficient.
        alpha_open = -np.pi / 2
        
        # Pivot at the hinge. Use a clear zone to avoid hitting the chest rim.
        why = reorient(r, held_lid, angle=alpha_open, pivot=p_hinge_xyz, 
                       clear=[(chest.center, chest.radius, chest.top)])
        if why:
            return s.fail(why)
            
        let_go(r, held_lid)

    # --- Put Cube inside Chest ---
    with step(r, 'place_cube') as s:
        # place_in puts the cube in the center of the chest.
        # Floor is 4mm. clear_over=0.10 ensures we clear the open lid.
        dest_cube = place_in(chest, cube, floor=0.004, clear_over=0.10)
            
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Close the Lid ---
    with step(r, 'close_lid') as s:
        # Update the lid's position in the scene after opening and placing.
        sc_final = see(r)
        lid_open = sc_final.get(lid)
        if lid_open is None:
            lid_open = sc_final.find('lid')
            if lid_open is None:
                return s.fail('perception')
            
        # Use a reachable dummy place for picking the elevated knob.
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
