from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open the hinged lid of a chest, put a cube inside, and close the lid.
    """
    # Phase 1: Perception
    # The chest base should be identified as a 'tray' because it is an open-top box.
    # The lid is a 'lid' (plate with a knob).
    # The cube is a 'block'.
    with step(r, 'perception') as s:
        sc = see(r)
        chest = sc.find('tray')
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if chest is None:
            return s.fail('perception')
        if lid is None:
            return s.fail('perception')
        if cube is None:
            return s.fail('perception')
        
        s.note(chest_id=chest.id, lid_id=lid.id, cube_id=cube.id)

    # Phase 2: Open the Lid
    # The lid is hinged along the back top edge (farthest from the robot base).
    # It swings up and back from 0 (shut) to 110 degrees.
    with step(r, 'open_lid') as s:
        # We open the lid to 90 degrees to ensure plenty of room for the cube.
        # 'side=far' corresponds to the hinge being at the back.
        res_open, why = move_along(r, about_hinge(lid, np.radians(90), side='far'))
        if res_open is None:
            return s.fail(why)
        s.note(moved_rad=res_open.moved)

    # Phase 3: Put the Cube into the Chest
    # The cube's destination is inside the chest tray.
    # The walls are 4mm thick, so floor=0.004 is appropriate.
    with step(r, 'place_cube') as s:
        # Define the place inside the chest.
        dest = place_in(chest, cube, floor=0.004)
        
        # Pick the cube for the destination.
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
        
        # Put the cube inside.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Close the Lid
    # Use the 'back' path returned by move_along to close the lid precisely.
    with step(r, 'close_lid') as s:
        res_close, why = move_along(r, res_open.back)
        if res_close is None:
            return s.fail(why)
        s.note(closed_rad=res_close.moved)

    return None

