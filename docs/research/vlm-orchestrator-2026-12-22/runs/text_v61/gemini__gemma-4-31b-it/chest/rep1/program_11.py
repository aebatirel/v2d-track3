from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    1. Identify the chest lid, the chest, and the cube.
    2. Open the lid by grasping the knob and swinging it up and back.
    3. Place the cube inside the open chest.
    4. Close the lid.
    """

    # --- Phase 1: Initial Perception ---
    with step(r, 'initial_perception') as s:
        sc = see(r)
        # The lid is specifically defined as a 'lid' (knob + plate).
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Find the cube. The chest (when shut) might also be seen as a block.
        all_blocks = sc.all(kind='block')
        blocks_excluding_lid = [b for b in all_blocks if b.id != lid.id]
        
        if not blocks_excluding_lid:
            return s.fail('perception')
        
        # The cube is the smallest block.
        cube = min(blocks_excluding_lid, key=lambda b: b.length * b.width)
        
        # Hinge Calculation:
        # Chest front faces the arm. Lid is hinged at the back top edge.
        # lid.center is the knob centre.
        # Lid depth (width of the chest's footprint) is typically lid.box.size[1].
        # The knob is 1 cm from the front edge. 
        # The distance from knob to hinge is (Total Depth - 1 cm).
        depth = lid.box.size[1] if lid.box else 0.06
        
        # The depth axis points from the arm base to the chest.
        depth_axis = lid.center / (np.linalg.norm(lid.center) + 1e-6)
        
        # Hinge xy is the back edge.
        hinge_xy = lid.center + (depth - 0.01) * depth_axis
        
        # Pivot must be a 3D point. Hinge is at the top of the chest.
        # lid.knob.base_top is the height of the lid's plate.
        hinge_z = lid.knob.base_top if lid.knob else 0.04
        hinge_xyz = np.r_[hinge_xy, hinge_z]
        
        s.note(u_depth=depth_axis, hinge_xyz=hinge_xyz, depth=depth)

    # --- Phase 2: Open Lid ---
    with step(r, 'open_lid') as s:
        # Use a dummy place to allow pick_for to plan a top-down grasp on the knob.
        dummy_place = place_at(lid.center, z=0.05)
        
        held_lid, why = pick_for(r, lid, dummy_place)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open. 
        # angle = pi/2 pitches the wrist to horizontal, swinging the lid up and back.
        res = reorient(r, held_lid, angle=np.pi/2, pivot=hinge_xyz, keep_above=0.02)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid)

    # --- Phase 3: Place Cube ---
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Once open, the chest interior should be identified as a 'tray'.
        chest = sc.find('tray')
        cube_now = sc.get(cube)
        
        if chest is None:
            # Fallback: look for a block near the hinge that isn't the cube.
            chest = sc.find('block', near=hinge_xy, within=0.1, exclude=[cube_now] if cube_now else [])
            if chest is None:
                return s.fail('perception')
        
        if cube_now is None:
            return s.fail('perception')
        
        # Place the cube inside the chest. Floor is 4mm thick.
        try:
            dest_cube = place_in(chest, cube_now, floor=0.004)
        except (ValueError, TypeError):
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
        # The lid is now tilted and may be seen as a 'block'.
        lid_now = sc.get(lid)
        if lid_now is None:
            # Find a block near the hinge that isn't the chest.
            chest_now = sc.find('tray') or sc.find('block', near=hinge_xy, within=0.1)
            candidates = sc.all(kind='block', near=hinge_xy, within=0.1)
            for c in candidates:
                if chest_now is None or c.id != chest_now.id:
                    lid_now = c
                    break
            if lid_now is None:
                return s.fail('perception')
        
        # Grasp the knob to close.
        # Use the center of the part as seen now.
        dummy_place_close = place_at(lid_now.center, z=0.05)
        held_lid, why = pick_for(r, lid_now, dummy_place_close)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid back to the flat position (angle = 0).
        res = reorient(r, held_lid, angle=0, pivot=hinge_xyz)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid)

    return None

