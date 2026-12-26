from lib7 import *
import numpy as np

def find_cube(sc, exclude=()):
    """Find the smallest block in the scene, as that is the cube."""
    blocks = sc.all('block', exclude=exclude)
    if not blocks:
        return None
    # The cube is small (2.0-2.4 cm), whereas chest walls or other blocks are larger.
    blocks.sort(key=lambda b: b.length * b.width)
    return blocks[0]

def find_chest(sc, cube=None):
    """Find the chest. It may be seen as a tray (when open) or a block."""
    # Try to find a tray first.
    chest = sc.find('tray')
    if chest is not None:
        return chest
    
    # If no tray, look for the largest block that isn't the cube.
    exclude = [cube] if cube else []
    blocks = sc.all('block', exclude=exclude)
    if blocks:
        blocks.sort(key=lambda b: b.length * b.width, reverse=True)
        return blocks[0]
    
    return None

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the hinged lid of the chest.
    2. Pick the cube and place it inside the chest.
    3. Close the lid.
    """

    # --- Phase 1: Open the Lid ---
    with step(r, 'open_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception: lid not found')
        
        # Lid is hinged along the back ('far' from robot).
        # 100 degrees is sufficient to open it and clear the way.
        open_path = about_hinge(lid, angle=np.radians(100), side='far')
        res, why = move_along(r, open_path, wrist='free')
        
        if res is None:
            return s.fail(why if why else 'unreachable')
        
        s.note(moved=res.moved, stopped=res.stopped)

    # --- Phase 2: Place the Cube in the Chest ---
    with step(r, 'place_cube') as s:
        sc = see(r)
        cube = find_cube(sc)
        if cube is None:
            return s.fail('perception: cube not found')
            
        chest = find_chest(sc, cube=cube)
        if chest is None:
            return s.fail('perception: chest not found')

        # We must use a place that ensures the cube is "inside" without 
        # triggering 'occupied' errors from the chest's own geometry.
        dest = None
        
        # If the chest is seen as a block, we look for the top opening.
        if chest.kind == 'block':
            ops = openings(chest)
            if ops:
                # To ensure the cube (max 2.4cm) is completely below the rim,
                # the bottom must be at least 2.4cm below the top.
                # depth=0.03m (3cm) ensures it is well inside.
                dest = place_in_opening(chest, ops[0], cube, depth=0.03, hover=0.04)
        
        # If the chest is seen as a tray or cup, place_in is appropriate.
        if dest is None and chest.kind in ('tray', 'cup'):
            try:
                # floor=0.004 corresponds to the chest's floor thickness.
                dest = place_in(chest, cube, floor=0.004, clear_over=0.05)
            except ValueError:
                pass

        # Absolute fallback (though likely to fail 'occupied' if the chest is a block).
        if dest is None:
            dest = place_at(chest.center, z=0.005, hover=0.06, 
                            clear=[(chest.center, chest.radius, chest.top)])

        # Try picking with 'mid' height for maximum stability on a cube.
        # If 'mid' fails, we try 'auto'.
        held = None
        last_why = None
        for at_val in ['mid', 'auto']:
            held, why = pick_for(r, cube, dest, at=at_val)
            if held is not None:
                break
            last_why = why
        
        if held is None:
            return s.fail(last_why if last_why else 'unreachable')

        # Put the cube into the chest.
        # compliant=True handles slight misalignments during insertion.
        # wait=0.4 ensures the cube settles before the arm releases.
        why_put = put(r, held, dest, compliant=True, wait=0.4)
        if why_put:
            return s.fail(why_put)

    # --- Phase 3: Close the Lid ---
    with step(r, 'close_lid') as s:
        # Use the recorded back-path from the opening phase to shut the lid.
        res_close, why_close = move_along(r, res.back, wrist='free')
        if res_close is None:
            # Fallback: replan a closing path if the cached one fails.
            sc_final = see(r)
            lid_now = sc_final.find('lid')
            if lid_now:
                close_path = about_hinge(lid_now, angle=0.0, side='far')
                res_close, why_close = move_along(r, close_path, wrist='free')
            
            if res_close is None:
                return s.fail(why_close if why_close else 'unreachable')
        
        s.note(moved=res_close.moved, stopped=res_close.stopped)

    return None
