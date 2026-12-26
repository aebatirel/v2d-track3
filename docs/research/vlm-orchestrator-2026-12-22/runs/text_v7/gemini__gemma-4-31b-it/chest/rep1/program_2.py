from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open the hinged lid of a chest, put a cube inside, and close the lid.
    The chest base is likely hidden under the lid at the start, 
    so we must open the lid before we can see the chest as a 'tray'.
    """
    # Phase 1: Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        # The cube is a small block. The chest base might be seen as a block 
        # if the lid is open, but when shut, it's usually merged with the lid.
        # We search for the smallest block to ensure we get the cube.
        blocks = sc.all(kind='block')
        cube = None
        if blocks:
            # Sort blocks by size (smallest first) to find the cube
            blocks.sort(key=lambda b: b.length)
            cube = blocks[0]
        
        if lid is None or cube is None:
            return s.fail('perception')
        s.note(lid_id=lid.id, cube_id=cube.id)

    # Phase 2: Open the Lid
    with step(r, 'open_lid') as s:
        # The lid is hinged along the back top edge (farthest from the robot base).
        # We open it to 90 degrees to provide clear access to the inside.
        # wrist='free' allows the ball knob to rotate in the gripper.
        res_open, why = move_along(r, about_hinge(lid, np.radians(90), side='far'), wrist='free')
        if res_open is None:
            return s.fail(why)
        s.note(moved_rad=res_open.moved)

    # Phase 3: Perception after opening
    with step(r, 'look_inside') as s:
        sc = see(r)
        # Now that the lid is open, the chest base should be identified as a 'tray'.
        chest = sc.find('tray')
        # Update the cube's identity in the new look.
        cube = sc.get(cube)
        
        if chest is None or cube is None:
            # If 'tray' is not found, try finding a block that isn't the cube.
            blocks = sc.all(kind='block')
            chest_block = None
            for b in blocks:
                if b.id != cube.id if cube else True:
                    chest_block = b
                    break
            if chest_block is None:
                return s.fail('perception')
            chest = chest_block
            
        s.note(chest_id=chest.id)

    # Phase 4: Put the Cube into the Chest
    with step(r, 'place_cube') as s:
        # The chest walls/floor are 4mm thick.
        # We use place_in, which requires a 'tray' or 'cup'.
        # If chest was found as a 'block', we hope it's treated as a container.
        try:
            dest = place_in(chest, cube, floor=0.004)
        except ValueError:
            # Fallback: place it at the center of the chest base
            dest = place_at(chest.center, z=0.004)
        
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 5: Close the Lid
    with step(r, 'close_lid') as s:
        # Use the return path provided by move_along to close the lid.
        res_close, why = move_along(r, res_open.back, wrist='free')
        if res_close is None:
            return s.fail(why)
        s.note(closed_rad=res_close.moved)

    return None

