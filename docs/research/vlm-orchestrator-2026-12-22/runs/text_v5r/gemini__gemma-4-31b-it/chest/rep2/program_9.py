from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a chest lid via its knob, put a cube inside, and close the lid.
    
    Engineering Strategy:
    1. Identify the lid and the cube.
    2. Determine the hinge position: The lid is hinged at the back edge.
       The knob is 1 cm from the front edge. The distance from the knob to 
       the hinge is (lid.width - 0.01).
    3. Open the lid: Pick the lid while shut, then reorient it up and back.
    4. Place the cube: Pick the cube and put it in the center of the chest.
    5. Close the lid: Pick the lid while open, then reorient it back to flat.
    """

    # --- Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
            
        # The chest front faces the robot. The radial vector is approx the front-to-back axis.
        u_depth = radial(lid.center)
        
        # Lid depth is lid.width (short side).
        # Hinge is at the back edge. Knob is 1cm from front.
        dist_knob_to_hinge = lid.width - 0.01
        p_hinge_xy = lid.knob.center + dist_knob_to_hinge * u_depth
        p_hinge_xyz = np.r_[p_hinge_xy, lid.knob.base_top]
        
        # Chest interior target for the cube.
        chest_interior_xy = lid.center

    # --- Open the Lid ---
    with step(r, 'open_lid') as s:
        # Pick for the shut position. We do not constrain pick_for with the open pose
        # to avoid 'later_unreachable' failures; we let reorient handle the motion.
        place_shut = place_at(lid.knob.center, z=lid.knob.base_top)
        
        held_lid, why = pick_for(r, lid, place_shut)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid up and back. 
        # Angle > 0 turns top towards base, < 0 turns top away.
        # Hinge is away from base, so swinging lid 'up and back' means knob moves away.
        alpha_open = -np.radians(70)
        why = reorient(r, held_lid, angle=alpha_open, pivot=p_hinge_xyz)
        if why:
            return s.fail(why)
            
        let_go(r, held_lid)

    # --- Put Cube inside Chest ---
    with step(r, 'place_cube') as s:
        # Use a high hover to clear the open lid.
        dest_cube = place_at(chest_interior_xy, z=0.004, hover=0.15)
            
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Close the Lid ---
    with step(r, 'close_lid') as s:
        # Look again to find the lid in its open position.
        sc_final = see(r)
        lid_open = sc_final.get(lid)
        if lid_open is None:
            lid_open = sc_final.find('lid')
            if lid_open is None:
                return s.fail('perception')
            
        # Pick the lid at its current open position.
        place_open = place_at(lid_open.knob.center, z=lid_open.knob.top)
        
        held_lid_close, why = pick_for(r, lid_open, place_open)
        if held_lid_close is None:
            return s.fail(why)
        
        # Rotate back to 0 degrees (flat). 
        # Since we picked it from above, the relative rotation to flatten it 
        # is the positive of the open angle.
        alpha_close = np.radians(70)
        why = reorient(r, held_lid_close, angle=alpha_close, pivot=p_hinge_xyz)
        if why:
            return s.fail(why)
            
        let_go(r, held_lid_close)

    return None
