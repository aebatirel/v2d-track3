from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the chest's hinged lid using its knob.
    2. Identify the cube and the chest.
    3. Pick the cube from the table and place it inside the chest.
    4. Close the lid.
    """
    
    # Phase 1: Find the lid and open it
    with step(r, 'open_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The lid is hinged along the back top edge (farthest from the arm base).
        # Opening to 100 degrees is safe (limit is 110).
        path_open = about_hinge(lid, np.radians(100), side='far')
        res, why = move_along(r, path_open)
        if res is None:
            return s.fail(why)
        s.note(moved=res.moved, stopped=res.stopped)

    # Phase 2: Find the cube and the chest
    # Need a new look after the lid has moved to identify the chest's interior and the cube.
    with step(r, 'perception_cube_chest') as s:
        sc = see(r)
        
        # 1. Identify the Cube: It's the smallest block on the table.
        blocks = sc.all('block')
        if not blocks:
            # Maybe the cube is seen as something else? Very unlikely.
            return s.fail('perception')
        
        # Sort blocks by area to find the smallest one (the cube).
        # Cube size: 2.0-2.4 cm.
        sorted_blocks = sorted(blocks, key=lambda b: b.length * b.width)
        cube = sorted_blocks[0]
        
        # Basic validation: the cube should be small.
        if cube.length > 0.04:
            return s.fail('perception')
        
        # 2. Identify the Chest: It can be perceived as a 'tray' or a 'block'.
        chest = sc.find('tray')
        if chest is None:
            # If not a tray, the chest is the largest remaining block that is not the cube
            # and has a significant width (the lid is thin, chest is 8-9 cm wide).
            candidates = [b for b in blocks if b.id != cube.id]
            if not candidates:
                return s.fail('perception')
            
            # Chest is the one with the largest area among the remaining blocks.
            chest = max(candidates, key=lambda b: b.length * b.width)
            
            # Validation: Chest should be roughly 8-9 cm wide.
            if chest.width < 0.04:
                return s.fail('perception')

    # Phase 3: Pick the cube and place it in the chest
    with step(r, 'place_cube') as s:
        # Determine the place for the cube.
        if chest.kind == 'tray':
            # If it's a tray, we can use the helper place_in.
            # Chest floor is approx 4mm thick.
            dest = place_in(chest, cube, floor=0.004)
        else:
            # If the chest is perceived as a block, we use place_at.
            # We set the target to the center of the block's top face.
            # hover must be high enough to clear the chest walls (~4cm).
            dest = place_at(
                chest.center, 
                z=0.004, 
                hover=chest.top + 0.03, 
                orient=None
            )
        
        # Pick the cube for this destination.
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
            
        # Put the cube in the chest.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Close the lid
    with step(r, 'close_lid') as s:
        # Use the .back path returned by the move_along call in Phase 1 to close the lid.
        res_close, why = move_along(r, res.back)
        if res_close is None:
            return s.fail(why)
        s.note(moved=res_close.moved, stopped=res_close.stopped)

    return None
