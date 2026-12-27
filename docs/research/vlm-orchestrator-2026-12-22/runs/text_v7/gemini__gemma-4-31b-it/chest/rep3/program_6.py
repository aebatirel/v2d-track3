from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the chest's hinged lid using its knob.
    2. Identify the cube and the chest, carefully excluding the open lid.
    3. Pick the cube and place it inside the chest.
    4. Close the lid.
    """
    
    # Phase 1: Find the lid and open it
    with step(r, 'open_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        lid_id = lid.id
        # Open the lid to ~100 degrees (end stop is 110).
        path_open = about_hinge(lid, np.radians(100), side='far')
        res, why = move_along(r, path_open)
        if res is None:
            return s.fail(why)
        s.note(moved=res.moved, stopped=res.stopped)

    # Phase 2: Perception - Find the cube and the chest
    # We need a new look because the lid has moved.
    with step(r, 'perception_cube_chest') as s:
        sc = see(r)
        
        # Identify the open lid first to avoid confusing it with the cube or chest.
        # The lid might now be perceived as a 'block' instead of a 'lid'.
        lid_now = sc.get(lid_id)
        if lid_now is None:
            # Fallback: if the ID is lost, the lid is likely a thin block that's currently high.
            blocks = sc.all('block')
            if blocks:
                # The lid is usually the thinnest block after opening.
                lid_now = min(blocks, key=lambda b: b.width)
            else:
                # Very rare failure case.
                return s.fail('perception')
        
        current_lid_id = lid_now.id
        
        # Identify the Cube: A small block that is NOT the lid.
        # Cube size: 2.0-2.4 cm.
        all_blocks = sc.all('block')
        cube = None
        for b in all_blocks:
            if b.id != current_lid_id and b.length < 0.04 and b.width < 0.04:
                cube = b
                break
        
        if cube is None:
            return s.fail('perception')
        
        # Identify the Chest: The remaining part that isn't the lid or the cube.
        # It could be a 'tray', 'cup', or 'block'.
        # We filter out the lid and the cube and pick the largest remaining object.
        candidates = [p for p in sc.parts if p.id != current_lid_id and p.id != cube.id]
        if not candidates:
            return s.fail('perception')
        
        # The chest is the largest of the remaining parts.
        chest = max(candidates, key=lambda p: (p.length if p.length else 0) * (p.width if p.width else 0))

    # Phase 3: Pick the cube and place it in the chest
    with step(r, 'place_cube') as s:
        # Use the chest's identity and kind to determine the placement.
        if chest.kind in ('tray', 'cup'):
            # For tray/cup, place_in is the standard.
            # Chest floor is approx 4mm thick.
            dest = place_in(chest, cube, floor=0.004)
        else:
            # For a generic block perception, we place at the center.
            # The cube should go to the floor height (0.004).
            # The hover must clear the chest's walls (~4cm).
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
        # Use the .back path provided by the original move_along call.
        res_close, why = move_along(r, res.back)
        if res_close is None:
            return s.fail(why)
        s.note(moved=res_close.moved, stopped=res_close.stopped)

    return None
