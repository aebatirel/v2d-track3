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
    
    # --- Phase 1: Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        # The chest is hidden under the lid at the start, so only the cube is seen as a block.
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
        
        # Record initial knob position for closing later.
        knob_pos = lid.knob.center
        knob_z = lid.knob.top
        
        # Calculate the hinge pivot point.
        # Chest front is towards the robot base (origin).
        # The lid's long axis (lid.axis) is either front-to-back or back-to-front.
        center_norm = np.linalg.norm(lid.center)
        dir_to_base = -lid.center / center_norm if center_norm > 1e-3 else np.array([1, 0])
        
        # U_front is the unit vector pointing from the hinge towards the front edge.
        u_front = lid.axis if np.dot(lid.axis, dir_to_base) > 0 else -lid.axis
        
        # The knob is 1 cm from the front edge.
        # The distance from the knob to the hinge (back edge) is length - 1 cm.
        # The hinge is in the direction -u_front from the knob.
        pivot_xy = lid.center + (lid.length - 0.01) * (-u_front)
        pivot = np.r_[pivot_xy, lid.knob.base_top]
        
        s.note(pivot=pivot)

    # --- Phase 2: Open Lid ---
    with step(r, 'open_lid') as s:
        # Use a dummy place at the knob's current position to plan the grasp.
        place_knob = place_at(knob_pos, z=knob_z)
        held_lid, why = pick_for(r, lid, place_knob)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid open. 
        # A positive angle in reorient generally moves the held part towards the base
        # (because the gripper tilts away from the base). Since the hinge is at the back,
        # moving the knob towards the base (relatively) should lift it.
        # However, the hinge only allows moving up and back (away from base).
        # Let's use math.pi/2; if it's the wrong way, the hinge stop will prevent damage.
        res = reorient(r, held_lid, angle=math.pi / 2, pivot=pivot, to=pivot)
        if res:
            # Release to allow moving the cube.
            let_go(r, held_lid)
            if res == 'dropped':
                return s.fail('dropped')
        else:
            let_go(r, held_lid)

    # --- Phase 3: Place Cube ---
    with step(r, 'place_cube') as s:
        # Look again. The open chest should now be seen as a 'tray' or a 'block'.
        sc = see(r)
        chest_tray = sc.find('tray')
        
        # Fallback: if not seen as a tray, find the large block that isn't the cube.
        if chest_tray is None:
            blocks = sc.all('block')
            # Filter out the cube using its ID.
            remaining = [b for b in blocks if b.id != cube.id]
            if not remaining:
                return s.fail('perception')
            chest_tray = max(remaining, key=lambda b: b.length)
        
        cube = sc.get(cube)
        if cube is None:
            return s.fail('perception')

        # Place the cube inside the chest. Floor is 4mm.
        # Using floor=0.004 as specified in the task description.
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
        
        # To close the lid, the most reliable way is to move the knob back to its 
        # initial shut position. Since it's hinged, it will swing shut.
        dest_close = place_at(knob_pos, z=knob_z)
        held_lid, why = pick_for(r, lid, dest_close)
        if held_lid is None:
            return s.fail(why)
        
        put_res = put(r, held_lid, dest_close)
        if put_res:
            return s.fail(put_res)

    return None

