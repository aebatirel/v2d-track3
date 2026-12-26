from lib7 import *
import numpy as np

def find_cube(sc, exclude=()):
    """Find the smallest block in the scene, as that is the cube."""
    blocks = sc.all('block', exclude=exclude)
    if not blocks:
        return None
    # The cube is small (2.0-2.4 cm), while chest walls/parts are larger.
    blocks.sort(key=lambda b: b.length * b.width)
    return blocks[0]

def find_chest(sc, cube=None):
    """Find the chest. When open, it is typically seen as a tray or block."""
    # Try to find a tray first (open chest often looks like a tray).
    chest = sc.find('tray')
    if chest is not None:
        return chest
    
    # If no tray, look for the largest block that isn't the cube.
    exclude = [cube] if cube else []
    blocks = sc.all('block', exclude=exclude)
    if blocks:
        blocks.sort(key=lambda b: b.length * b.width, reverse=True)
        return blocks[0]
    
    # Fallback to cup if it fits the dimensions.
    return sc.find('cup')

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
        # 100 degrees is enough to clear the way and allow a good grasp.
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

        # We determine the best destination to avoid the 'occupied' error.
        # 'place_in_opening' is the most robust way to place something into a hollowed block.
        dest = None
        ops = openings(chest)
        if ops:
            # Use the largest opening in the top face.
            # depth=0.02 ensures the cube (2cm) is pushed well below the rim.
            dest = place_in_opening(chest, ops[0], cube, depth=0.02, hover=0.03)
        
        # Fallback 1: use place_in if the chest is recognized as a tray or cup.
        if dest is None and chest.kind in ('tray', 'cup'):
            try:
                dest = place_in(chest, cube, floor=0.004, clear_over=0.05)
            except ValueError:
                pass

        # Fallback 2: use place_at. To avoid 'occupied' errors by the chest's own floor,
        # we set z slightly higher and rely on compliance.
        if dest is None:
            dest = place_at(chest.center, z=0.01, hover=0.06, 
                            clear=[(chest.center, chest.radius, chest.top)])

        # Try picking with a few different grip heights to find a reachable pose.
        held = None
        last_why = None
        for at_val in ['mid', 'auto', 'top']:
            held, why = pick_for(r, cube, dest, at=at_val)
            if held is not None:
                break
            last_why = why
        
        if held is None:
            return s.fail(last_why if last_why else 'unreachable')

        # Put the cube into the chest.
        # compliant=True helps the cube slide in if there's a slight misalignment.
        # wait=0.5 ensures the arm doesn't pull the cube back up during the release.
        why_put = put(r, held, dest, compliant=True, wait=0.5)
        if why_put:
            return s.fail(why_put)

    # --- Phase 3: Close the Lid ---
    with step(r, 'close_lid') as s:
        # Use the recorded back-path from the opening phase to shut the lid.
        res_close, why_close = move_along(r, res.back, wrist='free')
        if res_close is None:
            # Fallback: if the cached back-path fails, replan a closing path to 0 degrees.
            sc_final = see(r)
            lid_now = sc_final.find('lid')
            if lid_now:
                close_path = about_hinge(lid_now, angle=0.0, side='far')
                res_close, why_close = move_along(r, close_path, wrist='free')
            
            if res_close is None:
                return s.fail(why_close if why_close else 'unreachable')
        
        s.note(moved=res_close.moved, stopped=res_close.stopped)

    return None
