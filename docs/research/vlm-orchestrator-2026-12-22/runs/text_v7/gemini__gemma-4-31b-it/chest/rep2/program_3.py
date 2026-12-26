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
        
        # Identify the cube. In the initial look, the chest might be covered by the lid
        # and not seen as a separate part, or it might be seen as a large block.
        # The cube is always the smallest block in the scene.
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception: no blocks found')
        
        # Sort blocks by size (area) to distinguish the cube from the chest.
        all_blocks.sort(key=lambda b: b.length * b.width)
        cube = all_blocks[0]
        
        # The chest is fixed, front facing the arm, hinge at the back.
        # side='far' specifies the hinge edge.
        # An angle of 100 degrees is sufficient to clear the opening.
        # wrist='free' is used because the knob is a smooth ball.
        open_path = about_hinge(lid, angle=np.radians(100), side='far')
        res, why = move_along(r, open_path, wrist='free')
        
        if res is None:
            return s.fail(why if why else 'unreachable')
        
        s.note(moved=res.moved, stopped=res.stopped)

    # --- Phase 2: Placing the Cube in the Chest ---
    with step(r, 'place_cube') as s:
        # Look again to update the scene now that the lid is open.
        # The chest should now be clearly visible as a 'tray'.
        sc = see(r)
        
        # Re-identify parts using the updated look.
        chest = sc.find('tray')
        if chest is None:
            # Fallback: find the largest block that isn't the cube.
            all_blocks = sc.all('block')
            if len(all_blocks) < 2:
                return s.fail('perception: chest not found after opening')
            all_blocks.sort(key=lambda b: b.length * b.width, reverse=True)
            chest = all_blocks[0]
        
        # Re-identify the cube (the smallest block).
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception: cube lost')
        all_blocks.sort(key=lambda b: b.length * b.width)
        cube = all_blocks[0]

        # Use place_in for the tray. Floor is 4mm.
        # footprint=False allows for more flexible grasp planning in tight environments.
        if chest.kind == 'tray':
            dest = place_in(chest, cube, floor=0.004, footprint=False)
        else:
            # If for some reason it's still a block, place it at the center.
            dest = place_at(chest.center, z=0.004, hover=chest.top + 0.05, 
                            clear=[(chest.center, chest.radius, chest.top)])
        
        # Pick the cube for the destination.
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
        
        # Put the cube into the chest.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # --- Phase 3: Closing the Lid ---
    with step(r, 'close_lid') as s:
        # Use the reverse path provided by move_along to shut the lid.
        res_close, why = move_along(r, res.back, wrist='free')
        if res_close is None:
            return s.fail(why if why else 'unreachable')
        
        s.note(moved=res_close.moved, stopped=res_close.stopped)

    return None
