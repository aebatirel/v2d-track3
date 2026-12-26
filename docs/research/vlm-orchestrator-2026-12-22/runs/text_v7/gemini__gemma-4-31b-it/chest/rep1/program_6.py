from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open the hinged lid of a small chest, put a cube inside, and close the lid.
    
    Strategy:
    1. Identify the lid and the cube.
    2. Open the lid using the 'about_hinge' path.
    3. Identify the chest base. After opening the lid, the chest might be seen as a 
       'tray', 'cup', or 'block'.
    4. Place the cube into the chest using a safe hover to avoid collisions with walls.
    5. Close the lid using an explicit 'about_hinge' path back to 0 radians.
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
        # Open to ~100 degrees to ensure the cube has clear passage.
        # wrist='free' allows the ball knob to rotate in the gripper.
        res_open, why = move_along(r, about_hinge(lid, np.radians(100), side='far'), wrist='free')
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
        # Chests are often identified as 'tray' or 'cup'.
        chest = sc.find('tray')
        if chest is None:
            chest = sc.find('cup')
            
        if chest is None:
            # If not a tray/cup, it's the largest block that isn't the cube or the lid.
            blocks = sc.all(kind='block')
            best_chest = None
            for b in blocks:
                # Exclude the cube.
                if cube and b.id == cube.id:
                    continue
                # Exclude the lid (it might be seen as a block now that it's upright).
                if lid and b.id == lid.id:
                    continue
                # The chest base is the largest remaining block.
                if best_chest is None or (b.length * b.width) > (best_chest.length * best_chest.width):
                    best_chest = b
            chest = best_chest
            
        if chest is None:
            return s.fail('perception')
        s.note(chest_id=chest.id, chest_kind=chest.kind)

    # Phase 4: Put the Cube into the Chest
    with step(r, 'place_cube') as s:
        # The chest walls/floor are 4mm thick.
        try:
            if chest.kind in ('tray', 'cup'):
                # Use a moderate clear_over to avoid collision but remain reachable.
                dest = place_in(chest, cube, floor=0.004, clear_over=0.03)
            else:
                # For a block base, use place_at with a high hover to clear the walls.
                # Reference point (underside of cube) goes to 4mm.
                dest = place_at(chest.center, z=0.004, hover=0.1)
        except (ValueError, AttributeError):
            dest = place_at(chest.center, z=0.004, hover=0.1)
        
        # Use a standard grasp for the cube.
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 5: Close the Lid
    with step(r, 'close_lid') as s:
        # Use an explicit path to 0 radians to ensure the lid is shut completely.
        # Update the lid's reference in the scene first.
        sc = see(r)
        lid = sc.get(lid)
        if lid is None:
            # Try to find the lid again if it lost identity.
            lid = sc.find('lid')
            if lid is None:
                # If still not found, we might have closed it already or it's seen as a block.
                # Try the original lid if available.
                pass 
        
        # If we have a lid reference, close it.
        if lid:
            res_close, why = move_along(r, about_hinge(lid, 0.0, side='far'), wrist='free')
            if res_close is None:
                return s.fail(why)
            s.note(closed_rad=res_close.moved)
        else:
            # If lid perception failed here, we assume we must try with the original.
            # This is a fallback.
            res_close, why = move_along(r, about_hinge(lid, 0.0, side='far'), wrist='free')
            if res_close is None:
                return s.fail(why)

    return None

