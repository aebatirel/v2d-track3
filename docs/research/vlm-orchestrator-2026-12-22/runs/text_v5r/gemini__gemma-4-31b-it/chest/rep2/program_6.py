from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a chest lid via its knob, put a cube inside, and close the lid.
    
    Engineering Strategy:
    1. Perceive the chest lid (via its knob) and the cube.
    2. Establish the chest's depth axis using the radial vector from the robot base.
    3. Calculate the 3D position of the hinge (back edge of the chest).
    4. Open the lid: pick the knob and use 'reorient' to swing it up and back.
    5. Place the cube: pick the cube and place it inside the chest interior.
    6. Close the lid: pick the knob again and 'reorient' it back to the shut position.
    """
    
    # --- Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
            
        # Knob center is the lid's center.
        knob_pos = lid.center
        
        # The chest front faces the base. The depth axis points from front to back.
        u_depth = radial(knob_pos)
        
        # Chest depth is 5.8-6.6 cm. Knob is 1 cm from the front edge.
        # Hinge is at the back edge. 
        # Dist from knob to hinge is roughly 6.2cm - 1cm = 5.2cm.
        dist_knob_to_hinge = 0.052
        
        # Hinge is at the top edge of the chest walls (height approx 4cm).
        # MUST be a 3D point for reorient().
        p_hinge = np.r_[knob_pos + dist_knob_to_hinge * u_depth, 0.04]
        
        # Interior middle for the cube (approx 2-3cm behind the knob).
        chest_center = knob_pos + 0.025 * u_depth

    # --- Open the Lid ---
    with step(r, 'open_lid') as s:
        # The reference point for a lid is the middle of the plate's underside.
        # This is approximately at the chest wall height (0.04m).
        # Use a simple place_at as the constraint for pick_for.
        place_pick_lid = place_at(
            knob_pos, 
            z=0.04, 
            hover=0.06
        )
        
        held_lid, why = pick_for(r, lid, place_pick_lid)
        if held_lid is None:
            return s.fail(why)
        
        # Opening the lid: the knob (front) moves up and back (away from base).
        # Given the pivot is the hinge (further from base), a positive angle 
        # (pitching the hand towards the base) lifts the knob up.
        # Open to approx 60 degrees.
        why = reorient(r, held_lid, angle=np.radians(60), pivot=p_hinge)
        if why:
            return s.fail(why)
            
        let_go(r, held_lid)

    # --- Put Cube inside Chest ---
    with step(r, 'place_cube') as s:
        # Interior floor is approx 4mm thick. 
        # High hover (10cm) ensures we clear the chest walls (~4cm).
        dest_cube = place_at(chest_center, z=0.004, hover=0.10)
            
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
            
        # Pick the knob again.
        place_pick_lid_open = place_at(
            lid_open.center, 
            z=0.04, 
            hover=0.06
        )
        held_lid_open, why = pick_for(r, lid_open, place_pick_lid_open)
        if held_lid_open is None:
            return s.fail(why)
        
        # Rotate back to 0 degrees (flat).
        why = reorient(r, held_lid_open, angle=0, pivot=p_hinge)
        if why:
            return s.fail(why)
            
        let_go(r, held_lid_open)

    return None

