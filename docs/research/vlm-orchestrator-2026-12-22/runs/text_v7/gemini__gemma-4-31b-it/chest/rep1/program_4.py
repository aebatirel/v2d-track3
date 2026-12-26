from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open the hinged lid of a small chest, put a cube inside, and close the lid.
    
    The strategy:
    1. Identify the lid and the cube.
    2. Open the lid using the about_hinge path.
    3. Identify the chest base (which becomes visible after opening).
    4. Place the cube into the chest base.
    5. Close the lid using the reverse path from move_along.
    """

    # Phase 1: Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        
        # The cube is a small block. The chest base might also be seen as a block,
        # but the cube is significantly smaller.
        blocks = sc.all(kind='block')
        cube = None
        if blocks:
            # Sort blocks by length (smallest first) to isolate the cube.
            blocks.sort(key=lambda b: b.length)
            cube = blocks[0]
        
        if lid is None or cube is None:
            return s.fail('perception')
        s.note(lid_id=lid.id, cube_id=cube.id)

    # Phase 2: Open the Lid
    with step(r, 'open_lid') as s:
        # The lid is hinged along the back top edge (farthest from the robot base).
        # 90 degrees (pi/2 rad) is sufficient to clear the opening for the cube.
        # wrist='free' allows the ball knob to rotate in the gripper.
        res_open, why = move_along(r, about_hinge(lid, np.radians(90), side='far'), wrist='free')
        if res_open is None:
            return s.fail(why)
        s.note(moved_rad=res_open.moved)

    # Phase 3: Perception after opening
    with step(r, 'look_inside') as s:
        sc = see(r)
        # Update the cube's identity in the new look.
        cube = sc.get(cube)
        if cube is None:
            # Fallback: find the smallest block again.
            blocks = sc.all(kind='block')
            if not blocks:
                return s.fail('perception')
            blocks.sort(key=lambda b: b.length)
            cube = blocks[0]

        # Identify the chest base. 
        # When the lid is open, the chest interior is visible. It may be seen as a 'tray' or a 'block'.
        chest = sc.find('tray')
        if chest is None:
            blocks = sc.all(kind='block')
            best_block = None
            for b in blocks:
                if b.id == cube.id:
                    continue
                # The chest base must be resting on the table.
                if b.base > 0.01:
                    continue
                # Distinguish chest base from the open lid or other items by width.
                if best_block is None or b.width > best_block.width:
                    best_block = b
            chest = best_block
            
        if chest is None:
            return s.fail('perception')
        s.note(chest_id=chest.id)

    # Phase 4: Put the Cube into the Chest
    with step(r, 'place_cube') as s:
        # The chest walls/floor are 4mm thick. 
        # If chest is identified as a 'tray', place_in handles the geometry.
        # If it's a 'block', we use place_at at the center of the chest's floor.
        try:
            if chest.kind == 'tray':
                # floor=0.004 places the reference point (underside) at the floor height.
                dest = place_in(chest, cube, floor=0.004)
            else:
                # For a block, center is the xy of the top face. 
                # Since it's the chest base, that's the center of the floor.
                dest = place_at(chest.center, z=0.004)
        except (ValueError, AttributeError):
            dest = place_at(chest.center, z=0.004)
        
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 5: Close the Lid
    with step(r, 'close_lid') as s:
        # Use the reverse path provided by move_along (res_open.back) to shut the lid.
        res_close, why = move_along(r, res_open.back, wrist='free')
        if res_close is None:
            return s.fail(why)
        s.note(closed_rad=res_close.moved)

    return None
