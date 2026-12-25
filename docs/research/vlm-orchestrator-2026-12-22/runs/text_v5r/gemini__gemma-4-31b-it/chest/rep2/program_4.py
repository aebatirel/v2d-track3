from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a chest lid via its knob, put a cube inside, and close the lid.
    
    Engineering Strategy:
    1. Perceive the lid (knob) and the cube.
    2. Determine the depth axis (front-to-back) of the chest.
    3. Open the lid by picking the knob and using 'reorient' with a pivot at the hinge.
    4. Place the cube inside the chest.
    5. Close the lid by picking the knob and using 'reorient' back to 0 degrees.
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
        
        # Determine the depth axis (dir_depth) pointing from front to back.
        # The chest front faces the robot base, so dir_depth is roughly radial.
        dir_away = radial(knob_pos)
        # lid.normal is the axis across the long dimension.
        dir_depth = lid.normal * np.sign(np.dot(lid.normal, dir_away))
        
        # The hinge is at the back of the chest.
        # Chest depth is ~6cm, knob is ~1cm from the front. L approx 5cm.
        L = 0.05 
        p_hinge = np.array(knob_pos) + L * dir_depth
        
        # The target position for the cube is inside the chest.
        # Roughly 2-3 cm behind the knob.
        chest_center = np.array(knob_pos) + 0.025 * dir_depth

    # --- Open the Lid ---
    with step(r, 'open_lid') as s:
        # To open, we pick the knob and rotate it away from the base.
        # An angle of -60 degrees should open it sufficiently without hitting limits.
        # place_at used for pick_for to define the general area and reachability.
        place_pick_lid = place_at(knob_pos, z=lid.top)
        
        held_lid, why = pick_for(r, lid, place_pick_lid)
        if held_lid is None:
            return s.fail(why)
        
        # Rotate around the hinge. Negative angle pushes the knob away from the base.
        why = reorient(r, held_lid, angle=-np.radians(60), pivot=p_hinge)
        if why:
            return s.fail(why)
            
        # Release the lid so it stays open.
        let_go(r, held_lid)

    # --- Put Cube inside Chest ---
    with step(r, 'place_cube') as s:
        # Place the cube on the floor of the chest (floor thickness ~4mm).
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
        sc = see(r)
        lid_open = sc.get(lid)
        if lid_open is None:
            return s.fail('perception')
            
        # Pick the knob again.
        place_pick_lid_open = place_at(lid_open.center, z=lid_open.top)
        held_lid_open, why = pick_for(r, lid_open, place_pick_lid_open)
        if held_lid_open is None:
            return s.fail(why)
        
        # Rotate back to 0 degrees (flat).
        why = reorient(r, held_lid_open, angle=0, pivot=p_hinge)
        if why:
            return s.fail(why)
            
        let_go(r, held_lid_open)

    return None

