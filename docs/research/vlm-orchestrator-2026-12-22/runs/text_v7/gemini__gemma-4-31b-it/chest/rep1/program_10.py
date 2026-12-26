from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open the hinged lid of a small chest, put a cube inside, and close the lid.
    
    Strategy:
    1. Initial look to find the lid, the cube, and the chest base.
    2. Open the lid using 'move_along' and 'about_hinge'.
    3. Re-perceive to confirm cube and chest locations.
    4. Place the cube centrally into the chest.
    5. Close the lid using the return path.
    """

    # Phase 1: Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        
        # Identify the cube and the chest from the blocks.
        # The cube is the smallest block; the chest base is the largest block.
        blocks = sc.all(kind='block')
        if len(blocks) < 2:
            # In some scenes, the chest might be identified as a tray even when shut.
            # Or the cube might be missing.
            tray = sc.find('tray')
            if tray is None or not blocks:
                return s.fail('perception')
            
            # If we have a tray and some blocks, the block is likely the cube.
            chest = tray
            blocks.sort(key=lambda b: b.length)
            cube = blocks[0]
        else:
            # Sort blocks by size.
            blocks.sort(key=lambda b: b.length)
            cube = blocks[0]
            chest = blocks[-1]
        
        if lid is None or cube is None or chest is None:
            return s.fail('perception')
        
        s.note(lid_id=lid.id, cube_id=cube.id, chest_id=chest.id)

    # Phase 2: Open the Lid
    # The lid is hinged along the back top edge (farthest from the robot).
    with step(r, 'open_lid') as s:
        # Open to 100 degrees (approx 1.74 rad) to provide clear space for the cube.
        # wrist='free' allows the ball knob to rotate in the gripper.
        res_open, why = move_along(r, about_hinge(lid, np.radians(100), side='far'), wrist='free')
        if res_open is None:
            return s.fail(why)
        s.note(moved_rad=res_open.moved)

    # Phase 3: Perception after opening
    with step(r, 'look_inside') as s:
        sc = see(r)
        
        # Use identity tracking to find the cube and chest.
        cube = sc.get(cube)
        chest = sc.get(chest)
        
        # If the chest identity was lost or changed kind (e.g., from block to tray),
        # find the largest remaining part that isn't the cube or the lid.
        if chest is None:
            others = sc.all(exclude=(cube, sc.get(lid) if sc.get(lid) else lid))
            if others:
                others.sort(key=lambda p: p.length * p.width if hasattr(p, 'width') else 0)
                chest = others[-1]
            else:
                return s.fail('perception')

        if cube is None:
            # Fallback to find the smallest block again.
            blocks = sc.all(kind='block')
            if not blocks:
                return s.fail('perception')
            blocks.sort(key=lambda b: b.length)
            cube = blocks[0]
            
        s.note(chest_kind=chest.kind)

    # Phase 4: Put the Cube into the Chest
    with step(r, 'place_cube') as s:
        # Chest walls and floor are 4mm thick. 
        # We want the cube's underside at z=0.004 (sitting on the floor).
        try:
            if chest.kind == 'tray':
                # place_in handles targeting the interior opening of a tray.
                # clear_over=0.05 ensures we stay well above the walls.
                dest = place_in(chest, cube, floor=0.004, clear_over=0.05)
            elif chest.kind == 'cup':
                dest = place_in(chest, cube, floor=0.004, clear_over=0.05)
            else:
                # Fallback: Target the center of the chest block.
                dest = place_at(chest.center, z=0.004, hover=0.12)
        except (ValueError, AttributeError):
            dest = place_at(chest.center, z=0.004, hover=0.12)
        
        # Pick the cube and place it.
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
        
        # put() uses the defined hover and descent speed.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 5: Close the Lid
    # Use the '.back' path from the opening operation for consistency.
    with step(r, 'close_lid') as s:
        res_close, why = move_along(r, res_open.back, wrist='free')
        if res_close is None:
            # Final attempt: manually define a closing path if the saved one fails.
            sc = see(r)
            lid_now = sc.find('lid')
            if lid_now:
                res_close, why = move_along(r, about_hinge(lid_now, 0.0, side='far'), wrist='free')
                if res_close is None:
                    return s.fail(why)
            else:
                return s.fail('perception')
        s.note(closed_rad=res_close.moved)

    return None
