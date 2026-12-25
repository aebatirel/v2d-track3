from lib61 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the hinged lid by grasping the knob and moving it up and back.
    2. Place the cube inside the chest.
    3. Close the lid by moving the knob back to its starting position.
    """
    
    # --- Phase 1: Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
        
        # Record initial knob position and lid parameters for reference
        knob_pos = lid.knob.center
        knob_z = lid.knob.top
        
        # Determine the direction from the hinge to the front edge.
        # The chest's front face is towards the robot base (origin).
        # lid.axis is the long axis.
        dir_to_base = -lid.center / (np.linalg.norm(lid.center) + 1e-6)
        u_front = lid.axis if np.dot(lid.axis, dir_to_base) > 0 else -lid.axis
        u_back = -u_front
        
        s.note(u_front=u_front)

    # --- Phase 2: Open Lid ---
    with step(r, 'open_lid') as s:
        # To open the lid, we move the knob 'up and back'.
        # The hinge is at the back, so we move in the u_back direction.
        open_pos = knob_pos + u_back * 0.04  # Move 4cm back
        open_z = knob_z + 0.07             # Move 7cm up
        
        # We use place_at for the target position. 
        # pick_for will find a grasp compatible with this target.
        dest_open = place_at(open_pos, z=open_z)
        
        held_lid, why = pick_for(r, lid, dest_open)
        if held_lid is None:
            return s.fail(why)
        
        put_res = put(r, held_lid, dest_open)
        if put_res:
            return s.fail(put_res)

    # --- Phase 3: Place Cube ---
    with step(r, 'place_cube') as s:
        # Look again to find the cube and the chest (which might be seen as walls).
        sc = see(r)
        cube = sc.get(cube)
        if cube is None:
            return s.fail('perception')
        
        # The chest is located under the lid. 
        # Since the chest is not seen as a 'tray' (likely seen as 'wall's), 
        # we use place_at at the lid's center.
        # We set hover high (e.g., 10cm) to ensure we clear the chest's walls.
        chest_center = lid.center if lid else knob_pos
        dest_cube = place_at(chest_center, z=0.004, hover=0.10)
        
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        put_res = put(r, held_cube, dest_cube)
        if put_res:
            return s.fail(put_res)

    # --- Phase 4: Close Lid ---
    with step(r, 'close_lid') as s:
        # Look again to find the lid in its open position.
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # To close the lid, move the knob back to its original shut position.
        # The hinge will guide the plate back down.
        dest_close = place_at(knob_pos, z=knob_z)
        
        held_lid, why = pick_for(r, lid, dest_close)
        if held_lid is None:
            return s.fail(why)
        
        put_res = put(r, held_lid, dest_close)
        if put_res:
            return s.fail(put_res)

    return None

