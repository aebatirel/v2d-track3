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
    # Chest is usually a tray once open
    chest = sc.find('tray')
    if chest is not None:
        return chest
    
    # In some cases, it might be seen as a cup (as seen in practice traces)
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

    # --- Phase 1: Perception & Opening the Lid ---
    with step(r, 'open_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception: lid not found')
        
        # Identify cube now to ensure it's there, though we'll look again later
        cube = find_cube(sc)
        if cube is None:
            # We don't fail yet, maybe it's occluded or the arm is in the way
            s.note(cube_not_found_initially=True)

        # Open the lid. Hinged at the back ('far' from robot).
        # 100 degrees is enough to allow the cube to be placed inside.
        # wrist='free' because the knob is a smooth ball.
        open_path = about_hinge(lid, angle=np.radians(100), side='far')
        res, why = move_along(r, open_path, wrist='free')
        
        if res is None:
            return s.fail(why if why else 'unreachable')
        
        s.note(moved=res.moved, stopped=res.stopped)

    # --- Phase 2: Placing the Cube in the Chest ---
    with step(r, 'place_cube') as s:
        # Look again to find the open chest and current cube position
        sc = see(r)
        
        cube = find_cube(sc)
        if cube is None:
            return s.fail('perception: cube not found')
            
        chest = find_chest(sc, cube=cube)
        if chest is None:
            return s.fail('perception: chest not found')

        # Determine the destination based on the chest's perceived type
        if chest.kind in ('tray', 'cup'):
            # Floor thickness is 4mm. footprint=False helps with reachability
            dest = place_in(chest, cube, floor=0.004, footprint=False)
        else:
            # Fallback for block: place at center with specific height
            # reference point (underside) goes to z=0.004
            dest = place_at(chest.center, z=0.004, hover=chest.top + 0.05, 
                            clear=[(chest.center, chest.radius, chest.top)])
        
        # Pick the cube for the determined destination.
        # Using at='auto' for a stable, mid-height grasp.
        held, why = pick_for(r, cube, dest, at='auto')
        if held is None:
            # If auto fails, try high grasp to avoid the chest rim
            held, why = pick_for(r, cube, dest, at='top')
            if held is None:
                return s.fail(why)
        
        # Put the cube into the chest.
        # Using compliant=True can help if the cube fits tightly.
        why = put(r, held, dest, compliant=True)
        if why:
            return s.fail(why)

    # --- Phase 3: Closing the Lid ---
    with step(r, 'close_lid') as s:
        # Use the reverse path recorded from the original move_along to shut the lid.
        res_close, why = move_along(r, res.back, wrist='free')
        if res_close is None:
            # If the return path fails, try to plan a new closing path
            # though res.back is usually more reliable.
            lid_now = see(r).find('lid')
            if lid_now:
                close_path = about_hinge(lid_now, angle=0.0, side='far')
                res_close, why = move_along(r, close_path, wrist='free')
            
            if res_close is None:
                return s.fail(why if why else 'unreachable')
        
        s.note(moved=res_close.moved, stopped=res_close.stopped)

    return None
