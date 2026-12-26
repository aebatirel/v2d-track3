from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open the hinged lid of a small chest, put a cube inside, and close the lid.
    
    Strategy:
    1. Identify the lid and the cube.
    2. Open the lid using a hinged path (about_hinge).
    3. Identify the chest base. It may be seen as a 'tray', 'cup', or 'block'.
       Crucially, we avoid picking 'block' parts that are actually walls (high 'top').
    4. Place the cube into the chest base, using a high hover to avoid collision.
    5. Close the lid using the reverse path.
    """

    # Phase 1: Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        
        # The cube is a small block. We find all blocks and pick the smallest one.
        blocks = sc.all(kind='block')
        cube = None
        if blocks:
            blocks.sort(key=lambda b: b.length)
            cube = blocks[0]
        
        if lid is None or cube is None:
            return s.fail('perception')
        s.note(lid_id=lid.id, cube_id=cube.id)

    # Phase 2: Open the Lid
    with step(r, 'open_lid') as s:
        # The lid is hinged along the back top edge (farthest from the robot base).
        # 90 degrees is sufficient to clear the opening.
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
            blocks = sc.all(kind='block')
            if not blocks:
                return s.fail('perception')
            blocks.sort(key=lambda b: b.length)
            cube = blocks[0]

        # Identify the chest base. 
        # Chests are often identified as 'tray' or 'cup' due to their hollow nature.
        chest = sc.find('tray')
        if chest is None:
            chest = sc.find('cup')
        if chest is None:
            # If it's not a tray or cup, search for a block that is low to the table.
            # Walls have a high 'top' (~4cm), while the base/floor is very low (~4mm).
            blocks = sc.all(kind='block')
            best_floor = None
            for b in blocks:
                if b.id == cube.id:
                    continue
                # Floor is roughly 4mm; we use 1.5cm as a threshold to filter out walls.
                if b.top < 0.015:
                    if best_floor is None or b.length > best_floor.length:
                        best_floor = b
            chest = best_floor
            
        if chest is None:
            return s.fail('perception')
        s.note(chest_id=chest.id, chest_kind=chest.kind)

    # Phase 4: Put the Cube into the Chest
    with step(r, 'place_cube') as s:
        # The chest walls/floor are 4mm thick.
        # Use a generous clear_over/hover to avoid 'dropped' failures due to 
        # proximity to walls (collision during carry).
        try:
            if chest.kind in ('tray', 'cup'):
                # clear_over=0.05 adds a safety margin above the rim.
                dest = place_in(chest, cube, floor=0.004, clear_over=0.05)
            else:
                # For a block base, we use a high hover (10cm) to ensure clear passage.
                dest = place_at(chest.center, z=0.004, hover=0.1)
        except (ValueError, AttributeError):
            dest = place_at(chest.center, z=0.004, hover=0.1)
        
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
