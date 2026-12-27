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
            # Try finding a block with a knob if 'lid' kind is not detected
            # Although lib7 should categorize it as 'lid' given the knob description.
            return s.fail('perception')
        
        # The lid is hinged along the back top edge (farthest from the arm base).
        # Opening angle: 100 degrees is sufficient and within the 110 deg limit.
        path_open = about_hinge(lid, np.radians(100), side='far')
        res, why = move_along(r, path_open)
        if res is None:
            return s.fail(why)
        s.note(moved=res.moved, stopped=res.stopped)

    # Phase 2: Find the cube and the chest (which should now be seen as a tray)
    with step(r, 'perception_cube_chest') as s:
        sc = see(r)
        cube = sc.find('block') # The cube is the only block on the table now
        chest = sc.find('tray') # The open chest is now a tray
        
        if cube is None or chest is None:
            # If chest is not 'tray', it might still be 'block' (though unlikely if open)
            if chest is None:
                chest = sc.find('block', exclude=(cube,))
            
            if cube is None or chest is None:
                return s.fail('perception')

    # Phase 3: Pick the cube and place it in the chest
    with step(r, 'place_cube') as s:
        # Chest floor is 4mm thick.
        dest = place_in(chest, cube, floor=0.004)
        
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Close the lid
    with step(r, 'close_lid') as s:
        # Use the .back path returned by move_along to return the lid to the shut position.
        res_close, why = move_along(r, res.back)
        if res_close is None:
            return s.fail(why)
        s.note(moved=res_close.moved, stopped=res_close.stopped)

    return None

