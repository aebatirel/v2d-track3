from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open the hinged lid of a small chest, put a cube inside, and close the lid.
    
    Strategy:
    1. Initial look to find the lid and the cube.
    2. Open the lid using 'move_along' and 'about_hinge'. 
       Store the result to use its '.back' path for closing.
    3. Look again to identify the chest's interior.
    4. Place the cube into the chest using 'place_in' (or 'place_at' fallback).
    5. Close the lid using the saved return path (res_open.back).
    """

    # Phase 1: Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        
        # Identify the cube (the smallest block on the table).
        blocks = sc.all(kind='block')
        cube = None
        if blocks:
            # Sort by size to find the cube.
            blocks.sort(key=lambda b: b.length)
            cube = blocks[0]
        
        if lid is None or cube is None:
            return s.fail('perception')
        s.note(lid_id=lid.id, cube_id=cube.id)

    # Phase 2: Open the Lid
    # The lid is hinged along the back top edge (farthest from the robot).
    # 'about_hinge' with side='far' targets the back edge.
    # wrist='free' allows the ball knob to rotate in the gripper.
    with step(r, 'open_lid') as s:
        # Open to ~100 degrees to ensure the cube can be placed without hitting the lid.
        res_open, why = move_along(r, about_hinge(lid, np.radians(100), side='far'), wrist='free')
        if res_open is None:
            return s.fail(why)
        s.note(moved_rad=res_open.moved)

    # Phase 3: Perception after opening
    with step(r, 'look_inside') as s:
        sc = see(r)
        
        # Update cube's identity using the scene tracker.
        cube = sc.get(cube)
        if cube is None:
            # Fallback: find the smallest block again.
            blocks = sc.all(kind='block')
            if not blocks:
                return s.fail('perception')
            blocks.sort(key=lambda b: b.length)
            cube = blocks[0]

        # Identify the chest. Once open, the interior should be detected as a 'tray'.
        chest = sc.find('tray')
        if chest is None:
            chest = sc.find('cup')
            
        if chest is None:
            # Fallback: the largest block (excluding the cube) is likely the chest base.
            blocks = sc.all(kind='block')
            best_chest = None
            for b in blocks:
                if cube and b.id == cube.id:
                    continue
                if best_chest is None or (b.length * b.width) > (best_chest.length * best_chest.width):
                    best_chest = b
            chest = best_chest
            
        if chest is None:
            return s.fail('perception')
        s.note(chest_id=chest.id, chest_kind=chest.kind)

    # Phase 4: Put the Cube into the Chest
    with step(r, 'place_cube') as s:
        # Chest walls and floor are 4mm thick.
        # Use a higher clear_over to avoid collision with the open lid or rims.
        try:
            if chest.kind in ('tray', 'cup'):
                # floor=0.004 corresponds to the 4mm floor mentioned in the task.
                dest = place_in(chest, cube, floor=0.004, clear_over=0.05)
            else:
                # Fallback for blocks: target the center with a safe hover height.
                dest = place_at(chest.center, z=0.004, hover=0.12)
        except (ValueError, AttributeError):
            dest = place_at(chest.center, z=0.004, hover=0.12)
        
        # Pick the cube for the computed destination.
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
        
        # Place the cube inside.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 5: Close the Lid
    # Use the '.back' path returned by move_along during the opening phase.
    # This is the most reliable way to reverse the path of a bound part.
    with step(r, 'close_lid') as s:
        res_close, why = move_along(r, res_open.back, wrist='free')
        if res_close is None:
            # Fallback: manually define the closing path if .back failed.
            try:
                # Re-acquire lid from the current scene to be sure.
                sc = see(r)
                lid = sc.find('lid')
                if lid is None:
                    return s.fail('perception')
                res_close, why = move_along(r, about_hinge(lid, 0.0, side='far'), wrist='free')
                if res_close is None:
                    return s.fail(why)
            except Exception as e:
                return s.fail(f'close_lid_error: {str(e)}')
        s.note(closed_rad=res_close.moved)

    return None

