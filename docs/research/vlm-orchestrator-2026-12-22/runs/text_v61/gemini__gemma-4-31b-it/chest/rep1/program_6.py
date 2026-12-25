from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the hinged lid by grasping the knob and moving it up and back.
    2. Place the cube inside the chest.
    3. Close the lid by moving it back to its shut position.
    """

    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')

        if lid is None or cube is None:
            return s.fail('perception')

        # The chest is rectangular. length is the width (long), width is the depth (short).
        # lid.normal is the vector along the short axis.
        # We determine the depth direction (pointing away from the base).
        vec_to_lid = lid.center / (np.linalg.norm(lid.center) + 1e-6)
        u_depth = lid.normal if np.dot(lid.normal, vec_to_lid) > 0 else -lid.normal
        
        # The hinge is at the back top edge of the chest.
        # Reference point of a lid is the middle of the plate's underside.
        # Hinge XY is the back edge of the lid's plate.
        hinge_xy = lid.center + (lid.width / 2.0) * u_depth
        
        # Save the original center for closing.
        original_lid_center = lid.center
        
        s.note(u_depth=u_depth, hinge_xy=hinge_xy)

    # --- Phase 2: Open Lid ---
    with step(r, 'open_lid') as s:
        # To open the lid, we target the reference point (underside) to move up and back.
        # We keep the height and hover low to avoid 'unreachable' errors.
        # Target Z = 0.06m (roughly 6cm high), Hover = 0.08m.
        open_pos = hinge_xy
        open_z = 0.06
        dest_open = place_at(open_pos, z=open_z, hover=0.08)
        
        held_lid, why = pick_for(r, lid, dest_open)
        if held_lid is None:
            return s.fail(why)
        
        put_res = put(r, held_lid, dest_open)
        if put_res:
            return s.fail(put_res)

    # --- Phase 3: Place Cube ---
    with step(r, 'place_cube') as s:
        # Look again to update positions.
        sc = see(r)
        cube = sc.get(cube)
        if cube is None:
            return s.fail('perception')
        
        # Place cube inside the chest (center of the lid).
        # Floor is 4mm thick. Use a safe hover that clears the walls (~4cm).
        dest_cube = place_at(original_lid_center, z=0.004, hover=0.08)
        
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
        
        # Move the lid's reference point back to its shut position (the center of the chest).
        # Reference point z is approx 0 when shut.
        dest_close = place_at(original_lid_center, z=0.0, hover=0.08)
        
        held_lid, why = pick_for(r, lid, dest_close)
        if held_lid is None:
            return s.fail(why)
        
        put_res = put(r, held_lid, dest_close)
        if put_res:
            return s.fail(put_res)

    return None
