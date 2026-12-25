from lib61 import *
import numpy as np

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

        # The chest is rectangular. lid.length is the longer dimension (width), 
        # lid.width is the shorter dimension (depth).
        # The chest's front face is towards the arm's base.
        # Therefore, the depth axis is roughly the direction from the base to the chest.
        vec_to_lid = lid.center / (np.linalg.norm(lid.center) + 1e-6)
        
        # The depth axis is lid.normal. We align it with the vector to the lid.
        u_depth = lid.normal if np.dot(lid.normal, vec_to_lid) > 0 else -lid.normal
        
        # Hinge is at the back edge of the lid.
        # lid.width is the depth dimension.
        hinge_xy = lid.center + (lid.width / 2.0) * u_depth
        
        # Initial knob position for closing.
        knob_pos = lid.knob.center
        knob_z = lid.knob.top
        
        s.note(u_depth=u_depth, hinge_xy=hinge_xy)

    # --- Phase 2: Open Lid ---
    with step(r, 'open_lid') as s:
        # To open the lid, we move the knob 'up and back'.
        # The hinge is the pivot. If the lid is open ~90 degrees, the knob's 
        # projection on the table is near the hinge axis.
        # We set a target for the knob that is reachable and sufficiently high.
        # Previous failures were due to z being too high (e.g., 0.197m TCP).
        # Target z = 0.10m, hover = 0.13m.
        open_pos = hinge_xy
        open_z = 0.10
        dest_open = place_at(open_pos, z=open_z, hover=0.13)
        
        held_lid, why = pick_for(r, lid, dest_open)
        if held_lid is None:
            return s.fail(why)
        
        put_res = put(r, held_lid, dest_open)
        if put_res:
            return s.fail(put_res)

    # --- Phase 3: Place Cube ---
    with step(r, 'place_cube') as s:
        # Look again to ensure the cube is still where we think it is.
        sc = see(r)
        cube = sc.get(cube)
        if cube is None:
            return s.fail('perception')
        
        # The chest interior is centered at lid.center.
        # The floor is ~4mm thick. We use a hover that clears the chest walls.
        # Chest walls are ~4cm tall. 0.08m hover should be safe.
        dest_cube = place_at(lid.center, z=0.004, hover=0.08)
        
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
        
        # Move the knob back to its initial shut position.
        # We use the original knob_pos and knob_z.
        dest_close = place_at(knob_pos, z=knob_z, hover=0.13)
        
        held_lid, why = pick_for(r, lid, dest_close)
        if held_lid is None:
            return s.fail(why)
        
        put_res = put(r, held_lid, dest_close)
        if put_res:
            return s.fail(put_res)

    return None
