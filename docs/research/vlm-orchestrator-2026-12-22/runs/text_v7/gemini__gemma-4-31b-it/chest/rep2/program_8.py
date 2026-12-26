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
        sc = see(r)
        cube = find_cube(sc)
        if cube is None:
            return s.fail('perception: cube not found')
            
        chest = find_chest(sc, cube=cube)
        if chest is None:
            return s.fail('perception: chest not found')

        # We try a few combinations of placement strategy and grasp height 
        # to overcome potential 5-axis reachability issues.
        
        # Strategy 1: Standard place_in (high-level helper)
        # Using clear_over=0.02 (standard) to avoid making the trajectory too constrained.
        dest = place_in(chest, cube, floor=0.004, clear_over=0.02, footprint=False)
        dest.hover = 0.10 # Moderate hover to clear the chest walls
        
        held, why = None, None
        # Try 'mid' then 'top' grasp heights.
        for height in ['mid', 'top']:
            held, why = pick_for(r, cube, dest, at=height)
            if held: break
            
        # Strategy 2: Fallback to place_at (less restrictive than place_in)
        # place_in adds the container as an obstacle to the carry, which can restrict 
        # the available grasps. place_at removes this constraint.
        if held is None:
            dest_at = place_at(chest.center, z=0.004, hover=0.10, 
                               clear=[(chest.center, chest.radius, chest.top)])
            for height in ['mid', 'top']:
                held, why = pick_for(r, cube, dest_at, at=height)
                if held: 
                    dest = dest_at
                    break
        
        if held is None:
            return s.fail(why if why else 'unreachable')
        
        # Put the cube into the chest. 
        # compliant=True allows the cube to slide in if there is a slight misalignment.
        why = put(r, held, dest, compliant=True)
        if why:
            return s.fail(why)

    # --- Phase 3: Close the Lid ---
    with step(r, 'close_lid') as s:
        # Use the recorded back-path from the opening phase.
        res_close, why = move_along(r, res.back, wrist='free')
        if res_close is None:
            # Fallback: replan closing path if the back path fails.
            sc_final = see(r)
            lid_now = sc_final.find('lid')
            if lid_now:
                close_path = about_hinge(lid_now, angle=0.0, side='far')
                res_close, why = move_along(r, close_path, wrist='free')
            
            if res_close is None:
                return s.fail(why if why else 'unreachable')
        
        s.note(moved=res_close.moved, stopped=res_close.stopped)

    return None
