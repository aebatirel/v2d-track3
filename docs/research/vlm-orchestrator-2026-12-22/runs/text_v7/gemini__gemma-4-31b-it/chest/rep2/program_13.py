from lib7 import *
import numpy as np

def find_cube(sc, exclude=()):
    """Find the smallest block in the scene, as that is the cube."""
    blocks = sc.all('block', exclude=exclude)
    if not blocks:
        return None
    # The cube is small (2.0-2.4 cm), other blocks (like chest walls) are larger.
    blocks.sort(key=lambda b: b.length * b.width)
    return blocks[0]

def find_chest(sc, cube=None):
    """Find the chest. When open, it is typically seen as a tray."""
    # When the lid is open, the interior becomes visible and it's usually a tray.
    chest = sc.find('tray')
    if chest is not None:
        return chest
    
    # Fallback: it might be a cup if the walls are high, or a block.
    chest = sc.find('cup')
    if chest is not None:
        return chest
        
    exclude = [cube] if cube else []
    blocks = sc.all('block', exclude=exclude)
    if blocks:
        # The chest is the largest block remaining.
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
        
        # Opening the lid. Hinged along the back ('far' from robot).
        # 100 degrees is enough to clear the way for the cube.
        # wrist='free' as the knob is a smooth ball, allowing the part to rotate in the jaws.
        open_path = about_hinge(lid, angle=np.radians(100), side='far')
        res, why = move_along(r, open_path, wrist='free')
        
        if res is None:
            return s.fail(why if why else 'unreachable')
        
        s.note(moved=res.moved, stopped=res.stopped)

    # --- Phase 2: Place the Cube in the Chest ---
    with step(r, 'place_cube') as s:
        # Look again to get updated positions of the chest (now open) and the cube.
        sc = see(r)
        cube = find_cube(sc)
        if cube is None:
            return s.fail('perception: cube not found')
            
        chest = find_chest(sc, cube=cube)
        if chest is None:
            return s.fail('perception: chest not found')

        # We'll try a few target positions if the first one is unreachable.
        # This helps overcome kinematic constraints of the 5-axis arm.
        targets = [
            # Primary target: center of the chest.
            lambda c: place_in(c, cube, floor=0.004, clear_over=0.05, footprint=False),
            # Offset target: slightly towards the front (closer to base) to be safer from the lid.
            lambda c: place_at(c.center - 0.01 * radial(c.center), z=0.004, hover=0.06, 
                               clear=[(c.center, c.radius, c.top)]),
            # Standard center fallback using place_at.
            lambda c: place_at(c.center, z=0.004, hover=0.06, 
                               clear=[(c.center, c.radius, c.top)]),
        ]
        
        held = None
        last_why = None
        
        for target_fn in targets:
            dest = target_fn(chest)
            # Try different grasp heights for the cube to improve reachability.
            for at_val in ['mid', 'auto', 'top']:
                held, why = pick_for(r, cube, dest, at=at_val)
                if held is not None:
                    break
                last_why = why
            
            if held is not None:
                # Put the cube into the chest.
                # compliant=True allows for slight misalignment.
                # wait=0.5 ensures the cube settles firmly on the floor.
                why_put = put(r, held, dest, compliant=True, wait=0.5)
                if not why_put:
                    break # Success!
                else:
                    return s.fail(why_put)
        
        if held is None:
            return s.fail(last_why if last_why else 'unreachable')

    # --- Phase 3: Close the Lid ---
    with step(r, 'close_lid') as s:
        # Use the recorded back-path from the opening phase to shut the lid precisely.
        res_close, why_close = move_along(r, res.back, wrist='free')
        if res_close is None:
            # Fallback: if the back path fails, replan a closing path to angle 0.
            sc_final = see(r)
            lid_now = sc_final.find('lid')
            if lid_now:
                close_path = about_hinge(lid_now, angle=0.0, side='far')
                res_close, why_close = move_along(r, close_path, wrist='free')
            
            if res_close is None:
                return s.fail(why_close if why_close else 'unreachable')
        
        s.note(moved=res_close.moved, stopped=res_close.stopped)

    return None
