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
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception: lid not found')
        
        # Identify the cube. The cube is a small block (approx 2.2cm).
        # The chest might be seen as a block (if not a tray) and is larger (~8-9cm).
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception: no blocks found')
        
        # Filter blocks by size to find the cube (smallest block).
        all_blocks.sort(key=lambda b: b.length * b.width)
        cube = all_blocks[0]
        
        # Verify the cube is actually small enough to be the target.
        if cube.length > 0.04:
            return s.fail('perception: block found but too large to be the cube')

        # Open the lid. The lid is hinged at the back ('far' from the robot).
        # A 100-degree angle is sufficient to clear the opening.
        # wrist='free' because the knob is a smooth ball and can rotate in the jaws.
        open_path = about_hinge(lid, angle=np.radians(100), side='far')
        res, why = move_along(r, open_path, wrist='free')
        
        if res is None:
            return s.fail(why if why else 'unreachable')
        
        s.note(moved=res.moved, stopped=res.stopped)

    # --- Phase 2: Placing the Cube in the Chest ---
    with step(r, 'place_cube') as s:
        # Look again to update the scene now that the lid is open and the chest is visible.
        sc = see(r)
        
        # The chest should be seen as a 'tray' now.
        chest = sc.find('tray')
        if chest is None:
            # Fallback: the chest might still be a 'block'. It's the largest block in the scene.
            all_blocks = sc.all('block')
            if not all_blocks:
                return s.fail('perception: chest not found after opening')
            all_blocks.sort(key=lambda b: b.length * b.width, reverse=True)
            chest = all_blocks[0]
        
        # Re-identify the cube (the smallest block).
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception: cube lost')
        
        # We must exclude the chest if it's identified as a block.
        cube_candidates = [b for b in all_blocks if b.id != chest.id]
        if not cube_candidates:
            return s.fail('perception: cube not found')
        cube_candidates.sort(key=lambda b: b.length * b.width)
        cube = cube_candidates[0]

        # Use place_in if chest is a tray; otherwise, use place_at the chest's center.
        # Floor is 4mm thick as per description.
        if chest.kind == 'tray':
            dest = place_in(chest, cube, floor=0.004, footprint=False)
        else:
            # Chest is a block; the interior is roughly at chest.top - wall_thickness.
            # Using a standard height for the cube's bottom.
            dest = place_at(chest.center, z=0.006, hover=chest.top + 0.05, 
                            clear=[(chest.center, chest.radius, chest.top)])
        
        # Use at='top' for the grasp. Picking the cube from the top keeps the hand
        # higher during the 'put' action, which improves reachability in the SO-101's
        # lower workspace (avoiding joint limits when placing inside a box).
        held, why = pick_for(r, cube, dest, at='top')
        if held is None:
            # If 'top' fails, try the default 'auto'.
            held, why = pick_for(r, cube, dest, at='auto')
            if held is None:
                return s.fail(why)
        
        # Put the cube into the chest.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # --- Phase 3: Closing the Lid ---
    with step(r, 'close_lid') as s:
        # Use the reverse path provided by the original move_along (res.back) to shut the lid.
        res_close, why = move_along(r, res.back, wrist='free')
        if res_close is None:
            return s.fail(why if why else 'unreachable')
        
        s.note(moved=res_close.moved, stopped=res_close.stopped)

    return None
