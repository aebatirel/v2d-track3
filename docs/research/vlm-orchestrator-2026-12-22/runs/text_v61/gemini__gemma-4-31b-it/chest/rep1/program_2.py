from lib61 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the hinged lid using the knob.
    2. Place the cube inside the chest.
    3. Close the lid.
    """
    
    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        # Chest and cube are both blocks. Chest is larger (8-9cm) than cube (2-2.4cm).
        blocks = sc.all('block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Identify cube and chest by size
        sorted_blocks = sorted(blocks, key=lambda b: b.length)
        cube = sorted_blocks[0]
        chest = sorted_blocks[-1]
        
        if lid is None or cube is None or chest is None:
            return s.fail('perception')

    # Calculate the hinge pivot point (back top edge of the chest).
    # The chest's depth is chest.width (the shorter side).
    # normal_back is the unit vector pointing from the chest center to the back.
    # Since the front faces the arm base, the vector pointing away from the base is normal_back.
    normal_back = chest.normal if np.dot(chest.normal, chest.center) > 0 else -chest.normal
    pivot_xy = chest.center + (chest.width / 2) * normal_back
    pivot = np.r_[pivot_xy, chest.top]

    # --- Phase 2: Open Lid ---
    with step(r, 'open_lid') as s:
        # Plan a grasp for the lid's knob.
        # We use a dummy place at the knob's current position to guide pick_for.
        place_knob = place_at(lid.knob.center, z=lid.knob.top)
        held_lid, why = pick_for(r, lid, place_knob)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid open. 
        # A positive angle in reorient turns the part's top (the knob) towards the base.
        # Since the hinge is at the back, moving the knob towards the base lifts it up.
        # math.pi / 2 (90 deg) is sufficient to open the chest.
        res = reorient(r, held_lid, angle=math.pi / 2, pivot=pivot, to=pivot)
        if res:
            # Even if reorient returns a label, we should try to release to allow next steps.
            let_go(r, held_lid)
            if res == 'dropped':
                return s.fail('dropped')
        else:
            let_go(r, held_lid)

    # --- Phase 3: Place Cube ---
    with step(r, 'place_cube') as s:
        # Look again. The open chest should now be seen as a 'tray'.
        sc = see(r)
        chest_tray = sc.find('tray')
        
        # Fallback: if not seen as a tray, use the large block that isn't the cube.
        if chest_tray is None:
            blocks = sc.all('block')
            blocks = [b for b in blocks if b.id != cube.id]
            if not blocks:
                return s.fail('perception')
            chest_tray = max(blocks, key=lambda b: b.length)
        
        cube = sc.get(cube)
        if cube is None:
            return s.fail('perception')

        # Place the cube inside the chest. Floor is 4mm from task description.
        dest = place_in(chest_tray, cube, floor=0.004)
        held_cube, why = pick_for(r, cube, dest)
        if held_cube is None:
            return s.fail(why)
        
        put_res = put(r, held_cube, dest)
        if put_res:
            return s.fail(put_res)

    # --- Phase 4: Close Lid ---
    with step(r, 'close_lid') as s:
        # Look again to find the lid in its open position.
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Plan a grasp for the knob again.
        place_knob = place_at(lid.knob.center, z=lid.knob.top)
        held_lid, why = pick_for(r, lid, place_knob)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid shut: angle 0.0 is the flat (shut) position.
        res = reorient(r, held_lid, angle=0.0, pivot=pivot, to=pivot)
        if res:
            let_go(r, held_lid)
            if res == 'dropped':
                return s.fail('dropped')
        else:
            let_go(r, held_lid)

    return None
