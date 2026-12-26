from lib7 import *
import numpy as np

def find_cube(sc, exclude=()):
    """Find the smallest block in the scene, excluding given parts."""
    blocks = sc.all('block', exclude=exclude)
    if not blocks:
        return None
    # The cube is the smallest block (approx 2.2cm)
    blocks.sort(key=lambda b: b.length * b.width)
    return blocks[0]

def find_chest(sc, cube=None):
    """Find the chest, which could be a tray, cup, or the largest remaining block."""
    # Once open, the chest should be identified as a tray
    chest = sc.find('tray')
    if chest is not None:
        return chest
    
    # Fallback to cup
    chest = sc.find('cup')
    if chest is not None:
        return chest
        
    # Fallback: largest block that is not the cube
    exclude = [cube] if cube else []
    blocks = sc.all('block', exclude=exclude)
    if blocks:
        blocks.sort(key=lambda b: b.length * b.width, reverse=True)
        return blocks[0]
    
    return None

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the hinged lid of the chest using its knob.
    2. Pick the cube and place it inside the chest.
    3. Close the lid.
    """

    # --- Phase 1: Open the Lid ---
    with step(r, 'open_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception: lid not found')
        
        # Opening the lid. Hinged at the back ('far' from robot).
        # 100 degrees is typically sufficient for placement.
        # wrist='free' as the knob is a smooth ball.
        open_path = about_hinge(lid, angle=np.radians(100), side='far')
        res, why = move_along(r, open_path, wrist='free')
        
        if res is None:
            return s.fail(why if why else 'unreachable')
        
        s.note(moved=res.moved, stopped=res.stopped)

    # --- Phase 2: Place the Cube in the Chest ---
    with step(r, 'place_cube') as s:
        # Look again to find the open chest and current cube position
        sc = see(r)
        
        cube = find_cube(sc)
        if cube is None:
            return s.fail('perception: cube not found')
            
        chest = find_chest(sc, cube=cube)
        if chest is None:
            return s.fail('perception: chest not found')

        # Use floor=0.004 for the 4mm chest bottom.
        # clear_over=0.04 is usually enough to clear walls without pushing the arm too far.
        if chest.kind in ('tray', 'cup'):
            dest = place_in(chest, cube, floor=0.004, clear_over=0.04, footprint=False)
        else:
            # Fallback for block: center placement
            dest = place_at(chest.center, z=0.004, hover=0.1, 
                            clear=[(chest.center, chest.radius, chest.top)])
        
        # A moderate hover height avoids reachability issues common with 5-axis arms.
        dest.hover = 0.10

        # Attempt picking the cube. Try 'mid' first, then 'top' as a fallback.
        # If both fail, we might be hitting wrist limits at the 'put' location.
        held, why = pick_for(r, cube, dest, at='mid')
        if held is None:
            held, why = pick_for(r, cube, dest, at='top')
            if held is None:
                # Final attempt: if the destination is the problem, try a simpler place 
                # to see if we can at least pick the part.
                dummy_dest = place_at(cube.center, z=0.0, hover=0.1)
                held, why = pick_for(r, cube, dummy_dest, at='mid')
                if held is None:
                    return s.fail(why)
        
        # Put the cube into the chest. 
        # compliant=True allows the cube to slide in if there is a slight misalignment.
        why = put(r, held, dest, compliant=True)
        if why:
            return s.fail(why)

    # --- Phase 3: Close the Lid ---
    with step(r, 'close_lid') as s:
        # Use the recorded back-path from the opening phase for the most reliable closure.
        # If that fails, the lid might have moved or the path is now blocked.
        res_close, why = move_along(r, res.back, wrist='free')
        if res_close is None:
            # Fallback: replan closing path if the back path fails
            sc_final = see(r)
            lid_now = sc_final.find('lid')
            if lid_now:
                close_path = about_hinge(lid_now, angle=0.0, side='far')
                res_close, why = move_along(r, close_path, wrist='free')
            
            if res_close is None:
                return s.fail(why if why else 'unreachable')
        
        s.note(moved=res_close.moved, stopped=res_close.stopped)

    return None
