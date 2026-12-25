from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a chest lid via its knob, put a cube inside, and close the lid.
    
    Engineering Strategy:
    1. Perceive the lid (knob) and the cube.
    2. Use the radial direction from the robot base to determine the chest's depth axis.
    3. Open the lid by picking the knob and using 'reorient' with a pivot at the estimated hinge.
    4. Place the cube inside the chest using a high hover to clear the walls.
    5. Close the lid by picking the knob and reorienting it back to 0 degrees.
    """
    
    # --- Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
            
        # Lid center is the knob's center.
        knob_pos = lid.center
        
        # The chest front faces the base. The depth axis points from front to back.
        u_depth = radial(knob_pos)
        
        # Chest depth is 5.8-6.6 cm. Knob is 1 cm from the front edge.
        # Hinge is at the back edge.
        dist_knob_to_hinge = 0.052  # approx (6.2cm - 1cm)
        p_hinge = np.array(knob_pos) + dist_knob_to_hinge * u_depth
        
        # Target position for the cube: middle of the chest interior.
        # The interior floor is approx 4mm thick.
        # Position the cube slightly behind the knob.
        chest_center = np.array(knob_pos) + 0.025 * u_depth

    # --- Open the Lid ---
    with step(r, 'open_lid') as s:
        # To avoid 'unreachable' errors due to the robot's inner workspace limit,
        # we use a place with a very low hover and slightly shift the target away from the base.
        # The SO-101 can struggle with high Z when the TCP is too close to the base axis.
        place_pick_lid = place_at(
            knob_pos + 0.01 * u_depth, 
            z=lid.top, 
            hover=lid.top + 0.02
        )
        
        held_lid, why = pick_for(r, lid, place_pick_lid)
        if held_lid is None:
            return s.fail(why)
        
        # Rotation: The lid is hinged at the back. Opening it means swinging the knob 
        # up and back (away from the base). 
        # In reorient, pi/2 (90 deg) points the hand horizontal away from the base.
        # For the lid, this corresponds to the lid being upright.
        # We open it to 60 degrees.
        why = reorient(r, held_lid, angle=np.radians(60), pivot=p_hinge)
        if why:
            return s.fail(why)
            
        let_go(r, held_lid)

    # --- Put Cube inside Chest ---
    with step(r, 'place_cube') as s:
        # Use a high hover (10cm) to ensure the cube clears the chest's walls (approx 4cm).
        # Floor of the chest is approx 4mm.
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
            # Try to find any lid if the ID was lost.
            lid_open = sc_final.find('lid')
            if lid_open is None:
                return s.fail('perception')
            
        # Pick the knob again. Use a reachable place.
        place_pick_lid_open = place_at(
            lid_open.center + 0.01 * u_depth, 
            z=lid_open.top, 
            hover=lid_open.top + 0.02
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

