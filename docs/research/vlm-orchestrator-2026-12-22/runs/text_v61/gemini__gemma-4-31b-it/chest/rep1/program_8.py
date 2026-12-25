from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    1. Identify the chest (lid) and the cube.
    2. Open the hinged lid by grasping the knob and swinging it up and back.
    3. Place the cube inside the open chest.
    4. Close the lid by swinging it back to flat.
    """

    # --- Phase 1: Initial Perception ---
    with step(r, 'initial_perception') as s:
        sc = see(r)
        # The chest is a rectangular box. When shut, the lid is a 'lid' part.
        # The cube is a 'block'. Note: the chest itself might be seen as a 'block' if the lid is not detected.
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Find the cube. The chest (as a block) will be larger than the cube.
        # We exclude the lid from the block search.
        cube = sc.find('block', exclude=[lid])
        if cube is None:
            return s.fail('perception')

        # Determine depth axis. The chest front faces the arm base.
        # lid.normal is the unit vector across the long side (the depth axis).
        # Ensure u_depth points away from the robot base.
        vec_to_lid = lid.center / (np.linalg.norm(lid.center) + 1e-6)
        u_depth = lid.normal if np.dot(lid.normal, vec_to_lid) > 0 else -lid.normal
        
        # The lid is a flat plate. depth = lid.box.width (short side).
        depth = lid.box.width
        # The hinge is at the back edge, distance depth/2 from the center.
        hinge_xy = lid.center + (depth / 2.0) * u_depth
        
        s.note(u_depth=u_depth, hinge_xy=hinge_xy, depth=depth)

    # --- Phase 2: Open Lid ---
    with step(r, 'open_lid') as s:
        # We need a place to determine the grasp for pick_for. 
        # Since we will swing it, we pick a place near the center.
        # The knob is the feature; pick_for will handle it.
        dummy_place = place_at(lid.center, z=0.05)
        
        held_lid, why = pick_for(r, lid, dummy_place)
        if held_lid is None:
            return s.fail(why)
        
        # To open the lid (swing up and back), we pitch the hand.
        # angle = pi/2 moves the hand to be horizontal, pointing away from the base.
        # This swings the knob up and back around the hinge pivot.
        res = reorient(r, held_lid, angle=np.pi/2, pivot=hinge_xy, keep_above=0.02)
        if res:
            return s.fail(res)
        
        # Release the lid.
        let_go(r, held_lid)

    # --- Phase 3: Place Cube ---
    with step(r, 'place_cube') as s:
        sc = see(r)
        # After opening, the chest should be seen as a 'tray'.
        chest = sc.find('tray')
        cube_now = sc.get(cube)
        
        if chest is None:
            # Fallback: try to find a block near the original lid position.
            chest = sc.find('block', near=lid.center, within=0.1)
            if chest is None:
                return s.fail('perception')
        
        if cube_now is None:
            return s.fail('perception')
        
        # Place the cube in the chest. Floor is 4mm.
        try:
            dest_cube = place_in(chest, cube_now, floor=0.004)
        except ValueError:
            # Fallback to place_at if not a tray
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
        # The lid is now open, so it might be seen as a 'block'.
        lid_now = sc.get(lid)
        if lid_now is None:
            # Try to find it by color and proximity to the hinge.
            lid_now = sc.find('block', near=hinge_xy, within=0.1, color=lid.color)
            if lid_now is None:
                return s.fail('perception')
        
        # Grasp the knob again.
        dummy_place_close = place_at(lid_now.center, z=0.05)
        held_lid, why = pick_for(r, lid_now, dummy_place_close)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid back to the flat position (angle = 0).
        res = reorient(r, held_lid, angle=0, pivot=hinge_xy)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid)

    return None
