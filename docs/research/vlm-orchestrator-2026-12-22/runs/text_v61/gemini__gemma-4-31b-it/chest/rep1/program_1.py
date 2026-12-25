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
        # Chest and cube are both blocks at the start. 
        # Cube is small (2.0-2.4cm), chest is larger (8.0-9.2cm).
        blocks = sc.all('block')
        if len(blocks) < 2:
            # If chest is not seen as a block yet, we might only see the cube.
            # But the chest is 3.6-4.2cm tall, so it should be seen.
            return s.fail('perception')
        
        # Sort by length to distinguish cube from chest
        sorted_blocks = sorted(blocks, key=lambda b: b.length)
        cube = sorted_blocks[0]
        chest = sorted_blocks[-1]
        
        if lid is None or cube is None or chest is None:
            return s.fail('perception')

    # Calculate the hinge pivot point.
    # The chest's long axis is its width (8-9.2cm), short axis is its depth (5.8-6.6cm).
    # In lib61 'block', length is the long side, width is the short side.
    # The front faces the base. The normal (across long axis) points front or back.
    normal_back = chest.normal if np.dot(chest.normal, chest.center) > 0 else -chest.normal
    # Pivot is the midpoint of the back edge of the chest.
    # Chest.center is the center of the box; we move half the depth (chest.width) towards the back.
    pivot_xy = chest.center + (chest.width / 2) * normal_back
    pivot = np.r_[pivot_xy, chest.top]

    # --- Phase 2: Open Lid ---
    with step(r, 'open_lid') as s:
        # Use a dummy place at the knob to plan the grasp.
        place_knob = place_at(lid.knob.center, z=lid.knob.top)
        held_lid, why = pick_for(r, lid, place_knob)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid open: -pi/2 radians (90 deg) moves the top away from the robot base.
        # The lid swings "up and back".
        res = reorient(r, held_lid, angle=-math.pi / 2, pivot=pivot, to=pivot)
        if res:
            # Put the lid back down (or just let go if it's stiff)
            # Let's just let go. The lid is stiff and stays put.
            # However, the robot might still be holding it.
            # We need to fold away to see again.
            r.let_go()
            if res == 'dropped':
                return s.fail('dropped')
        else:
            r.let_go()

    # --- Phase 3: Place Cube ---
    with step(r, 'place_cube') as s:
        # Look again to find the chest's interior, which should now be a 'tray'.
        sc = see(r)
        # The open chest is now a 'tray'.
        chest_tray = sc.find('tray')
        if chest_tray is None:
            # Fallback: find the largest block that isn't the cube
            blocks = sc.all('block')
            blocks = [b for b in blocks if b.id != cube.id]
            if not blocks:
                return s.fail('perception')
            chest_tray = max(blocks, key=lambda b: b.length)
        
        cube = sc.get(cube)
        if cube is None:
            return s.fail('perception')

        # Place the cube inside. Depth of chest floor is 4mm from task description.
        dest = place_in(chest_tray, cube, floor=0.004)
        held_cube, why = pick_for(r, cube, dest)
        if held_cube is None:
            return s.fail(why)
        
        put_res = put(r, held_cube, dest)
        if put_res:
            return s.fail(put_res)

    # --- Phase 4: Close Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        place_knob = place_at(lid.knob.center, z=lid.knob.top)
        held_lid, why = pick_for(r, lid, place_knob)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid shut: 0 radians is flat.
        res = reorient(r, held_lid, angle=0.0, pivot=pivot, to=pivot)
        if res:
            r.let_go()
            if res == 'dropped':
                return s.fail('dropped')
        else:
            r.let_go()

    return None

