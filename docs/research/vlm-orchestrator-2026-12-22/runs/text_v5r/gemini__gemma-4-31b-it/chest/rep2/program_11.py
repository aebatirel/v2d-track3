from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a chest lid via its knob, put a cube inside, and close the lid.
    
    Engineering Strategy:
    1. Identify the lid and the cube.
    2. Precisely determine the hinge position.
       The lid is a Part. Its long axis (lid.axis) is the width of the chest.
       Its normal (lid.normal) is the depth axis.
    3. Open the lid:
       - The lid rotates about the hinge axis (lid.axis).
       - A positive angle in reorient(pivot=hinge) swings the knob up and away from the base,
         while tilting the knob's top towards the base.
       - We pick the knob and use reorient to swing it to ~80 degrees.
    4. Put the cube:
       - Pick the cube and place it in the chest's center.
       - Use a high hover to clear the open lid.
    5. Close the lid:
       - Pick the open lid's knob and swing it back to 0 degrees.
    """

    # --- Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
            
        # Determine the front-to-back direction.
        # lid.normal is the unit vector across the long side.
        # Chest front faces the robot, so the vector from base to chest is front-to-back.
        u_depth = lid.normal if np.dot(lid.normal, radial(lid.center)) > 0 else -lid.normal
        
        # Hinge is at the back top edge.
        # Lid depth is lid.width (short side). Knob is 1cm from front edge.
        dist_knob_to_hinge = lid.width - 0.01
        p_hinge_xy = lid.knob.center + dist_knob_to_hinge * u_depth
        # The hinge is at the top of the lid plate.
        p_hinge_xyz = np.r_[p_hinge_xy, lid.knob.base_top]
        
        # Target for the cube.
        chest_interior_xy = lid.center

    # --- Open the Lid ---
    with step(r, 'open_lid') as s:
        # Pick the knob.
        # Use a place that is just the knob's position to guide the grasp.
        place_for_pick = place_at(lid.knob.center, z=lid.knob.base_top, hover=0.06)
        
        held_lid, why = pick_for(r, lid, place_for_pick)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid up and back. 
        # According to reorient docs: angle > 0 turns the part's top towards the base.
        # Rotating +80 deg about the back hinge moves the knob up and away.
        alpha_open = np.radians(80)
        why = reorient(r, held_lid, angle=alpha_open, pivot=p_hinge_xyz)
        if why:
            return s.fail(why)
            
        let_go(r, held_lid)

    # --- Put Cube inside Chest ---
    with step(r, 'place_cube') as s:
        # Use a high hover to avoid hitting the open lid.
        dest_cube = place_at(chest_interior_xy, z=0.004, hover=0.15)
            
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Close the Lid ---
    with step(r, 'close_lid') as s:
        # Look again to find the open lid and its updated knob position.
        sc_final = see(r)
        lid_open = sc_final.get(lid)
        if lid_open is None:
            lid_open = sc_final.find('lid')
            if lid_open is None:
                return s.fail('perception')
            
        # Pick the lid at its current open position.
        place_for_pick_open = place_at(lid_open.knob.center, z=lid_open.knob.top, hover=0.06)
        
        held_lid_close, why = pick_for(r, lid_open, place_for_pick_open)
        if held_lid_close is None:
            return s.fail(why)
        
        # Rotate back to 0 degrees.
        # Since we are at +80 deg, we rotate by -80 deg.
        alpha_close = -np.radians(80)
        why = reorient(r, held_lid_close, angle=alpha_close, pivot=p_hinge_xyz)
        if why:
            return s.fail(why)
            
        let_go(r, held_lid_close)

    return None
