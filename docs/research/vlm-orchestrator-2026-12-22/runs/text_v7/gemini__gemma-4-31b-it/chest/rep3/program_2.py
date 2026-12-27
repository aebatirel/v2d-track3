from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the chest's hinged lid using its knob.
    2. Pick the cube from the table.
    3. Place the cube inside the chest.
    4. Close the lid.
    """
    
    # Phase 1: Find the lid and open it
    with step(r, 'open_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The lid is hinged along the back top edge (farthest from the arm base).
        # Opening to 100 degrees is well within the 110 deg limit.
        path_open = about_hinge(lid, np.radians(100), side='far')
        res, why = move_along(r, path_open)
        if res is None:
            return s.fail(why)
        s.note(moved=res.moved, stopped=res.stopped)

    # Phase 2: Find the cube and the chest
    with step(r, 'perception_cube_chest') as s:
        sc = see(r)
        chest = sc.find('tray')
        blocks = sc.all('block')
        
        if chest is None or not blocks:
            # Fallback if chest is not seen as a tray
            if chest is None:
                # Chest is typically the largest non-cube block if not a tray
                # But based on traces, it should be a tray when open.
                chest = sc.find('block', exclude=()) # temporary
            if not blocks:
                return s.fail('perception')
        
        # The cube is the smallest block in the scene (approx 2cm)
        # Chest walls might be seen as blocks, but they are larger.
        cube = min(blocks, key=lambda b: b.length * b.width)
        
        # Re-verify chest as tray
        if chest is None or chest.kind != 'tray':
            # If chest was not a tray, it might be the largest block that isn't the cube
            remaining_blocks = [b for b in blocks if b.id != cube.id]
            if not remaining_blocks:
                return s.fail('perception')
            chest = max(remaining_blocks, key=lambda b: b.length * b.width)
            # Note: place_in requires a tray or cup. If it's a block, 
            # we might need a different approach, but the trace shows it's a tray.

    # Phase 3: Pick the cube and place it in the chest
    with step(r, 'place_cube') as s:
        # Chest floor is 4mm thick.
        # place_in requires the container to be a 'tray' or 'cup'.
        if chest.kind not in ('tray', 'cup'):
            return s.fail('perception')
            
        dest = place_in(chest, cube, floor=0.004)
        
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Close the lid
    with step(r, 'close_lid') as s:
        # Use the .back path returned by move_along to return the lid to shut.
        res_close, why = move_along(r, res.back)
        if res_close is None:
            return s.fail(why)
        s.note(moved=res_close.moved, stopped=res_close.stopped)

    return None
