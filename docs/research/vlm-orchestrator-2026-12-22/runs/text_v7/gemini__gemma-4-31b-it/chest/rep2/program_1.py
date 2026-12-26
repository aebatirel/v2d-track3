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
        # The cube is identified as kind='block'.
        cube = sc.find('block')
        
        if lid is None:
            return s.fail('perception: lid not found')
        if cube is None:
            return s.fail('perception: cube not found')
        
        # The chest's front faces the robot, so the hinge is at the back ('far' side).
        # Opening to 90 degrees (pi/2 rad) is sufficient to put the cube inside.
        # wrist='free' is used because the knob is a ball, allowing the lid to rotate 
        # without requiring the gripper to match the rotation perfectly.
        open_path = about_hinge(lid, angle=np.radians(90), side='far')
        res, why = move_along(r, open_path, wrist='free')
        
        if res is None:
            return s.fail(why if why else 'unreachable')
        
        s.note(moved=res.moved, stopped=res.stopped)

    # --- Phase 2: Placing the Cube in the Chest ---
    with step(r, 'place_cube') as s:
        # Look again to identify the chest now that the lid is open.
        # An open chest should be seen as a 'tray' (a box with a large opening).
        sc = see(r)
        chest = sc.find('tray')
        cube = sc.find('block')
        
        if chest is None:
            # Fallback: if not seen as a tray, try to find a block that is not the cube
            # and is near where the chest was.
            chest = sc.find('block', exclude=(cube if cube else ()))
            if chest is None:
                return s.fail('perception: chest not found after opening')
        
        if cube is None:
            return s.fail('perception: cube not found')

        # The chest's inner floor is 4mm above the table.
        dest = place_in(chest, cube, floor=0.004)
        
        # Plan the grasp based on the destination to ensure reachability.
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
        
        # Put the cube into the chest.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # --- Phase 3: Closing the Lid ---
    with step(r, 'close_lid') as s:
        # The move_along result provides the reverse path to close the lid.
        res_close, why = move_along(r, res.back, wrist='free')
        if res_close is None:
            return s.fail(why if why else 'unreachable')
        
        s.note(moved=res_close.moved, stopped=res_close.stopped)

    return None

