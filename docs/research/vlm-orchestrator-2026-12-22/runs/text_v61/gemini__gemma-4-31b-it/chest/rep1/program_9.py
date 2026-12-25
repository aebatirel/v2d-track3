from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    1. Identify the chest lid and the cube.
    2. Open the lid by grasping the knob and swinging it up and back using the hinge as a pivot.
    3. Place the cube inside the open chest.
    4. Close the lid by swinging it back to flat.
    """

    # --- Phase 1: Initial Perception ---
    with step(r, 'initial_perception') as s:
        sc = see(r)
        # The lid is specifically defined as a part with a knob and a plate.
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The cube is a block. The chest (when shut) might also be seen as a block.
        # We exclude the lid from the search. The cube is the smaller block.
        blocks = sc.all(kind='block', exclude=[lid])
        if not blocks:
            return s.fail('perception')
        
        # The cube is significantly smaller than the chest.
        cube = min(blocks, key=lambda b: b.length * b.width)
        
        # Calculate the hinge position.
        # lid.box.size is (length, width) where length >= width.
        # For this chest, length is the width of the chest and width is the depth.
        depth = lid.box.size[1]
        
        # The arm is at the front, chest is in front of it.
        # The depth axis (u_depth) points from the front of the chest to the back.
        vec_to_lid = lid.center / (np.linalg.norm(lid.center) + 1e-6)
        # lid.box.v is the unit vector along the shorter dimension (depth).
        u_depth = lid.box.v if np.dot(lid.box.v, vec_to_lid) > 0 else -lid.box.v
        
        # The hinge is at the back edge of the lid.
        hinge_xy = lid.center + (depth / 2.0) * u_depth
        
        s.note(u_depth=u_depth, hinge_xy=hinge_xy, depth=depth)

    # --- Phase 2: Open Lid ---
    with step(r, 'open_lid') as s:
        # Define a dummy place to help pick_for plan the grasp on the knob.
        # The knob is the feature; pick_for(r, lid, ...) will handle the grasp.
        dummy_place = place_at(lid.center, z=0.05)
        
        held_lid, why = pick_for(r, lid, dummy_place)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open. The hinge is the pivot.
        # angle = -pi/2 pitches the hand 'away from the base'.
        # With the hand at the front and pivot at the back, this lifts the lid.
        res = reorient(r, held_lid, angle=-np.pi/2, pivot=hinge_xy, keep_above=0.02)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid)

    # --- Phase 3: Place Cube ---
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Once open, the chest should be seen as a 'tray'.
        chest = sc.find('tray')
        cube_now = sc.get(cube)
        
        if chest is None:
            # Fallback: the chest might still be a 'block'.
            chest = sc.find('block', near=lid.center, within=0.1, exclude=[cube_now] if cube_now else [])
            if chest is None:
                return s.fail('perception')
        
        if cube_now is None:
            return s.fail('perception')
        
        # Place the cube in the chest. Floor is 4mm thick.
        try:
            # Attempt to use the tray helper if it is indeed a tray.
            dest_cube = place_in(chest, cube_now, floor=0.004)
        except (ValueError, TypeError):
            # Fallback to a simple position if not a tray.
            dest_cube = place_at(chest.center, z=0.004)
            
        held_cube, why = pick_for(r, cube_now, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        put_res = put(r, held_cube, dest_cube)
        if put_res:
            return s.fail(put_res)

    # --- Phase 4: Close Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # The lid is now open (tilted). It might be seen as a 'block' instead of a 'lid'.
        lid_now = sc.get(lid)
        if lid_now is None:
            # Look for the part near the hinge that isn't the chest or the cube.
            candidates = sc.all(kind='block', near=hinge_xy, within=0.1)
            # The chest (tray/block) and cube are already there; the lid is the other one.
            # We look for the one closest to where the lid's center was, excluding the chest.
            chest_now = sc.find('tray') or sc.find('block', near=lid.center, within=0.05)
            lid_now = None
            for c in candidates:
                if c != chest_now:
                    lid_now = c
                    break
            
            if lid_now is None:
                return s.fail('perception')
        
        # Grasp the knob of the open lid.
        dummy_place_close = place_at(lid_now.center, z=0.05)
        held_lid, why = pick_for(r, lid_now, dummy_place_close)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid back to the shut position (angle = 0).
        res = reorient(r, held_lid, angle=0, pivot=hinge_xy)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid)

    return None
