from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the hinged lid by grasping the knob and swinging it up and back.
    2. Place the cube inside the chest (which is perceived as a tray when open).
    3. Close the lid by swinging it back to its flat position.
    """

    # --- Phase 1: Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')

        if lid is None or cube is None:
            return s.fail('perception')

        # The chest front faces the base. The lid's width is the chest's depth.
        # lid.normal is the unit vector along the depth axis.
        vec_to_lid = lid.center / (np.linalg.norm(lid.center) + 1e-6)
        u_depth = lid.normal if np.dot(lid.normal, vec_to_lid) > 0 else -lid.normal
        
        # We assume lid.center is the reference point for place_at actions.
        original_ref_xy = lid.center
        
        # To open the lid, we move the reference point (plate center) towards the hinge.
        # The hinge is at the back top edge. moving the ref point there swings the lid open.
        # lid.width is the depth of the chest.
        open_ref_xy = original_ref_xy + (lid.width * 0.5) * u_depth
        
        s.note(u_depth=u_depth, open_ref_xy=open_ref_xy)

    # --- Phase 2: Open Lid ---
    with step(r, 'open_lid') as s:
        # Target a position that swings the lid open (approx 90 degrees).
        # Use a safe hover to avoid collisions during the swing.
        dest_open = place_at(open_ref_xy, z=0.05, hover=0.10)
        
        held_lid, why = pick_for(r, lid, dest_open)
        if held_lid is None:
            return s.fail(why)
        
        put_res = put(r, held_lid, dest_open)
        if put_res:
            return s.fail(put_res)

    # --- Phase 3: Place Cube ---
    with step(r, 'place_cube') as s:
        # After opening the lid, the chest is perceived as a 'tray'.
        sc = see(r)
        chest = sc.find('tray')
        cube = sc.get(cube)
        
        if chest is None:
            # Fallback: if not a tray, find the block that is closest to original_ref_xy
            chest = sc.find('block', near=original_ref_xy, within=0.1)
            if chest is None:
                return s.fail('perception')
        
        if cube is None:
            return s.fail('perception')
        
        # Use place_in for containers. Floor is 4mm.
        try:
            dest_cube = place_in(chest, cube, floor=0.004, hover=0.08)
        except ValueError:
            # If chest isn't a tray/cup, use place_at
            dest_cube = place_at(chest.center, z=0.004, hover=0.08)
        
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        put_res = put(r, held_cube, dest_cube)
        if put_res:
            return s.fail(put_res)

    # --- Phase 4: Close Lid ---
    with step(r, 'close_lid') as s:
        # The lid may now be perceived as a 'block' because it's tilted.
        sc = see(r)
        # Try to find the lid by ID first, then by color.
        lid_now = sc.get(lid)
        if lid_now is None:
            lid_now = sc.find('block', color=lid.color)
            if lid_now is None:
                lid_now = sc.find('lid')
                if lid_now is None:
                    return s.fail('perception')
        
        # Move the reference point back to its original shut position.
        dest_close = place_at(original_ref_xy, z=0.0, hover=0.10)
        
        held_lid, why = pick_for(r, lid_now, dest_close)
        if held_lid is None:
            return s.fail(why)
        
        put_res = put(r, held_lid, dest_close)
        if put_res:
            return s.fail(put_res)

    return None

