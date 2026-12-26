from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open the hinged lid of a small chest, put a cube inside, and close the lid.
    
    Strategy:
    1. Identify the lid and the cube from the initial look.
    2. Open the lid using 'about_hinge' with the 'far' side (hinge is at the back).
    3. Perform a second look to find the chest's interior (should be a 'tray' or 'cup').
    4. Use 'place_in' to put the cube into the chest.
    5. Close the lid using 'about_hinge' back to 0 radians.
    """

    # Phase 1: Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        
        # The cube is a small block.
        blocks = sc.all(kind='block')
        cube = None
        if blocks:
            # Sort by length to pick the smallest block (the cube)
            blocks.sort(key=lambda b: b.length)
            cube = blocks[0]
        
        if lid is None or cube is None:
            return s.fail('perception')
        s.note(lid_id=lid.id, cube_id=cube.id)

    # Phase 2: Open the Lid
    with step(r, 'open_lid') as s:
        # The lid is hinged along the back top edge (farthest from the robot).
        # Opening to ~100 degrees (approx 1.75 rad) ensures the cube can be placed clearly.
        # wrist='free' allows the ball knob to rotate in the gripper.
        try:
            res_open, why = move_along(r, about_hinge(lid, np.radians(100), side='far'), wrist='free')
            if res_open is None:
                return s.fail(why)
            s.note(moved_rad=res_open.moved)
        except Exception as e:
            return s.fail(f'open_lid_error: {str(e)}')

    # Phase 3: Perception after opening
    with step(r, 'look_inside') as s:
        sc = see(r)
        
        # Update the cube's identity.
        cube = sc.get(cube)
        if cube is None:
            # Re-find the smallest block if identity was lost.
            blocks = sc.all(kind='block')
            if not blocks:
                return s.fail('perception')
            blocks.sort(key=lambda b: b.length)
            cube = blocks[0]

        # Identify the chest base. Once open, it should be a 'tray' or 'cup'.
        chest = sc.find('tray')
        if chest is None:
            chest = sc.find('cup')
            
        if chest is None:
            # Fallback: Find the largest block that isn't the cube or the lid.
            blocks = sc.all(kind='block')
            best_chest = None
            for b in blocks:
                if cube and b.id == cube.id:
                    continue
                # If we still have a lid reference, exclude it.
                lid_now = sc.get(lid)
                if lid_now and b.id == lid_now.id:
                    continue
                if best_chest is None or (b.length * b.width) > (best_chest.length * best_chest.width):
                    best_chest = b
            chest = best_chest
            
        if chest is None:
            return s.fail('perception')
        s.note(chest_id=chest.id, chest_kind=chest.kind)

    # Phase 4: Put the Cube into the Chest
    with step(r, 'place_cube') as s:
        # Use place_in for the container. 
        # For 'tray' or 'cup', place_in handles the interior logic and avoids 'occupied'.
        try:
            if chest.kind in ('tray', 'cup'):
                # Floor is 4mm thick; clear_over ensures we don't hit the rim.
                dest = place_in(chest, cube, floor=0.004, clear_over=0.04)
            else:
                # If it's a block, place_in will fail. We try place_at, but this 
                # might trigger 'occupied' because the library sees the block as solid.
                dest = place_at(chest.center, z=0.004, hover=0.1)
        except (ValueError, AttributeError):
            dest = place_at(chest.center, z=0.004, hover=0.1)
        
        # Grasp the cube for the destination.
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
        
        # Put the cube in.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 5: Close the Lid
    with step(r, 'close_lid') as s:
        # Update the lid reference.
        sc = see(r)
        lid_now = sc.get(lid)
        if lid_now is None:
            lid_now = sc.find('lid')
            
        if lid_now is None:
            # Fallback to original if identity is lost but we must try to close.
            lid_now = lid
        
        # The lid might be misclassified as a 'cup' or 'block' while open.
        # 'about_hinge' requires the part to be recognized as having straight sides.
        try:
            # Try closing with side='far'.
            res_close, why = move_along(r, about_hinge(lid_now, 0.0, side='far'), wrist='free')
            if res_close is None:
                return s.fail(why)
            s.note(closed_rad=res_close.moved)
        except ValueError:
            # If it fails due to lack of straight sides (e.g., misclassified as a cup),
            # we try to provide the hinge and axis manually.
            try:
                # Hinge is at the back of the chest.
                # chest.center is middle; depth approx 6cm. Hinge is depth/2 from center.
                depth = 0.06
                p_hinge = np.r_[chest.center + (depth/2) * radial(chest.center), chest.top]
                axis_hinge = chest.axis
                res_close, why = move_along(r, about_hinge(lid_now, 0.0, hinge=p_hinge, axis=axis_hinge), wrist='free')
                if res_close is None:
                    return s.fail(why)
                s.note(closed_rad=res_close.moved)
            except Exception as e:
                return s.fail(f'close_lid_error: {str(e)}')
        except Exception as e:
            return s.fail(f'close_lid_error: {str(e)}')

    return None

