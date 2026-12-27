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
    # Need a new look after the lid has moved
    with step(r, 'perception_cube_chest') as s:
        sc = see(r)
        
        # Find the chest: it should be seen as a tray once opened.
        chest = sc.find('tray')
        
        # Find the cube: filter blocks by size and shape to avoid picking 
        # up other rectangular objects or chest parts.
        blocks = sc.all('block')
        cube = None
        if blocks:
            # A cube is approximately 2-2.4cm and should have a square-ish footprint.
            candidates = []
            for b in blocks:
                if b.box:
                    ratio = b.length / b.width if b.width > 0 else 100
                    if 0.7 < ratio < 1.3 and 0.01 < b.length < 0.04:
                        candidates.append(b)
            
            if candidates:
                # Pick the one closest to 2.2cm
                cube = min(candidates, key=lambda b: abs(b.length - 0.022))
            else:
                # Fallback: find the smallest block that isn't extremely thin
                # (Scene 2 had a very thin block that fooled the previous version).
                sorted_blocks = sorted(blocks, key=lambda b: b.length * b.width)
                for b in sorted_blocks:
                    ratio = b.length / b.width if b.width > 0 else 100
                    if ratio < 2.0:
                        cube = b
                        break
        
        if cube is None:
            return s.fail('perception')
        
        if chest is None:
            # Fallback: the chest might be the largest block that isn't the cube.
            remaining = [b for b in blocks if b.id != cube.id]
            if not remaining:
                return s.fail('perception')
            chest = max(remaining, key=lambda b: b.length * b.width)
            
    # Phase 3: Pick the cube and place it in the chest
    with step(r, 'place_cube') as s:
        # place_in requires a tray or cup. If our fallback found a block,
        # we'll have to use place_at or hope the tray detection works.
        if chest.kind not in ('tray', 'cup'):
            # If not a tray, we try to treat it as a block and place inside its footprint.
            # However, the simulator usually recognizes it as a tray when open.
            return s.fail('perception')
            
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
        # Use the .back path returned by the original move_along to return to shut.
        res_close, why = move_along(r, res.back)
        if res_close is None:
            return s.fail(why)
        s.note(moved=res_close.moved, stopped=res_close.stopped)

    return None
