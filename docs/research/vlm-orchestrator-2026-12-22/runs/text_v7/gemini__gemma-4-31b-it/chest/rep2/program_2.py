from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the hinged lid of the chest using its knob.
    2. Pick the cube from the table and place it inside the chest.
    3. Close the lid of the chest.
    """

    # --- Phase 1: Perception & Opening the Lid ---
    with step(r, 'open_lid') as s:
        sc = see(r)
        # The lid is identified as kind='lid' because it has a knob on a plate.
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception: lid not found')
        
        # Identify the chest to avoid picking it up instead of the cube.
        # The chest is either seen as a 'tray' or as the 'block' closest to the lid.
        chest = sc.find('tray')
        if chest is None:
            chest = sc.find('block', near=lid.center)
        
        # The cube is the block that is not the chest or the lid.
        # Since sc.find('block') returns the largest block (the chest), we exclude it.
        cube = sc.find('block', exclude=[chest, lid])
        if cube is None:
            return s.fail('perception: cube not found')

        # The chest's front faces the robot, so the hinge is at the back ('far' side).
        # Opening to 90 degrees is sufficient to place the cube inside.
        # wrist='free' is used because the knob is a ball, allowing it to turn in the jaws.
        open_path = about_hinge(lid, angle=np.radians(90), side='far')
        res, why = move_along(r, open_path, wrist='free')
        
        if res is None:
            return s.fail(why if why else 'unreachable')
        
        s.note(moved=res.moved, stopped=res.stopped)

    # --- Phase 2: Placing the Cube in the Chest ---
    with step(r, 'place_cube') as s:
        # Look again to update part positions and identities after the lid moved.
        sc = see(r)
        
        # Re-identify the chest (it might now be seen as a 'tray' if it wasn't before).
        chest = sc.find('tray')
        if chest is None:
            # Fallback to the block near where the lid was.
            # Use the previous lid object to find the new one.
            old_lid = sc.get(lid)
            if old_lid is None:
                # If lid is not found, use original center.
                chest = sc.find('block', near=lid.center)
            else:
                chest = sc.find('block', near=old_lid.center)
        
        # Re-identify the cube.
        cube = sc.find('block', exclude=[chest])
        if cube is None:
            return s.fail('perception: cube not found')

        if chest is None:
            return s.fail('perception: chest not found after opening')

        # Define the destination inside the chest.
        # place_in requires a 'tray' or 'cup'. If it's a 'block', we use place_at.
        if chest.kind == 'tray':
            # footprint=False makes the grasp search more permissive, avoiding 'unreachable'
            # errors caused by overly strict descent clearance requirements.
            dest = place_in(chest, cube, floor=0.004, footprint=False)
        else:
            # Chest is identified as a block. Use its center and a high hover.
            dest = place_at(chest.center, z=0.004, hover=chest.top + 0.03, 
                            clear=[(chest.center, chest.radius, chest.top)])
        
        # Plan the grasp. pick_for ensures the grasp is reachable for the destination.
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
        
        # Put the cube into the chest.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # --- Phase 3: Closing the Lid ---
    with step(r, 'close_lid') as s:
        # The move_along result provides the reverse path to shut the lid.
        res_close, why = move_along(r, res.back, wrist='free')
        if res_close is None:
            return s.fail(why if why else 'unreachable')
        
        s.note(moved=res_close.moved, stopped=res_close.stopped)

    return None
