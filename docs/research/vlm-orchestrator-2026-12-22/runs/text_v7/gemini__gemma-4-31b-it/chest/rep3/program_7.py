from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the hinged lid using the knob.
    2. Identify the cube and the chest.
    3. Pick the cube and place it inside the chest, shifted forward to avoid the open lid.
    4. Close the lid.
    """
    
    # Phase 1: Find the lid and open it
    with step(r, 'open_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Open the lid to ~100 degrees. The hinge is at the back (side='far').
        path_open = about_hinge(lid, np.radians(100), side='far')
        res, why = move_along(r, path_open)
        if res is None:
            return s.fail(why)
        s.note(moved=res.moved, stopped=res.stopped)

    # Phase 2: Perception - Find the cube and the chest
    with step(r, 'perception_cube_chest') as s:
        sc = see(r)
        
        # Find the Cube: A small block on the table.
        # Cube size is 2.0-2.4 cm.
        all_blocks = sc.all('block')
        cube = None
        for b in all_blocks:
            # The chest is much larger (8-9 cm), the lid is also larger.
            if b.length < 0.04 and b.width < 0.04:
                cube = b
                break
        
        if cube is None:
            return s.fail('perception')
        
        # Find the Chest:
        # The chest is usually seen as a 'tray' when open.
        chest = sc.find('tray')
        if chest is None:
            # Fallback: the largest remaining block.
            candidates = [p for p in sc.parts if p.id != cube.id]
            if not candidates:
                return s.fail('perception')
            chest = max(candidates, key=lambda p: (p.length if p.length else 0) * (p.width if p.width else 0))

    # Phase 3: Pick the cube and place it in the chest
    with step(r, 'place_cube') as s:
        # Use place_in for containers. 
        # Chest floor is approx 4mm thick.
        if chest.kind in ('tray', 'cup'):
            # We reduce clear_over slightly to help with reachability.
            dest = place_in(chest, cube, floor=0.004, clear_over=0.015)
        else:
            # Fallback for generic block perception.
            dest = place_at(chest.center, z=0.004, hover=chest.top + 0.03)
        
        # The open lid is at the back of the chest. To avoid 'occupied' errors
        # caused by the lid being perceived as overlapping the target,
        # we shift the target forward (towards the robot base).
        # The chest front faces the base.
        norm_center = np.linalg.norm(chest.center)
        if norm_center > 0:
            vec_to_base = -chest.center / norm_center
            # Shift the destination forward by 2 cm.
            dest.xy = dest.xy + vec_to_base * 0.02
        
        # Pick the cube for this modified destination.
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
            
        # Put the cube in the chest.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Close the lid
    with step(r, 'close_lid') as s:
        # Use the .back path provided by the move_along call to close the lid.
        res_close, why = move_along(r, res.back)
        if res_close is None:
            return s.fail(why)
        s.note(moved=res_close.moved, stopped=res_close.stopped)

    return None

