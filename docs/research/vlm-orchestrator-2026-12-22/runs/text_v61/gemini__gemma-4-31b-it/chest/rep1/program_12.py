from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    1. Identify the chest lid, the cube, and calculate the hinge position.
    2. Open the lid by grasping the knob and swinging it up and back.
    3. Place the cube inside the open chest.
    4. Close the lid.
    """

    # --- Phase 1: Initial Perception ---
    with step(r, 'initial_perception') as s:
        sc = see(r)
        # The lid is a 'lid' (knob + plate).
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Find the cube. The cube is a block.
        all_blocks = sc.all(kind='block')
        # Exclude the lid if it was seen as a block (though sc.find('lid') should have it).
        blocks_excluding_lid = [b for b in all_blocks if b.id != lid.id]
        
        if not blocks_excluding_lid:
            return s.fail('perception')
        
        # The cube is the smallest block.
        cube = min(blocks_excluding_lid, key=lambda b: b.length * b.width)
        
        # Hinge Calculation:
        # The lid's long side (lid.length) is the chest's width.
        # The lid's short side (lid.width) is the chest's depth.
        depth = lid.width
        
        # depth_axis: the unit vector from front to back.
        # The chest faces the arm, so the normal of the long axis points away from the base.
        depth_axis = lid.normal if lid.normal is not None else None
        if depth_axis is None:
            # Fallback to center vector
            depth_axis = lid.center / (np.linalg.norm(lid.center) + 1e-6)
        else:
            # Ensure it points away from the arm's base
            if np.dot(depth_axis, lid.center) < 0:
                depth_axis = -depth_axis
        
        # The knob is 1 cm from the front edge.
        # The hinge is at the back edge.
        # hinge_xy = knob_center + (total_depth - 1cm) * depth_axis.
        hinge_xy = lid.center + (depth - 0.01) * depth_axis
        
        # The hinge is at the height of the lid's plate.
        hinge_z = lid.knob.base_top if lid.knob else 0.04
        hinge_xyz = np.r_[hinge_xy, hinge_z]
        
        s.note(u_depth=depth_axis, hinge_xyz=hinge_xyz, depth=depth)

    # --- Phase 2: Open Lid ---
    with step(r, 'open_lid') as s:
        # Use a dummy place to get a top-down grasp on the knob.
        dummy_place = place_at(lid.center, z=0.06)
        
        held_lid, why = pick_for(r, lid, dummy_place)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open.
        # angle = np.pi/3 (60 degrees) is usually enough to let the cube in.
        # pivot=hinge_xyz ensures it rotates around the back edge.
        # keep_above=0.0 avoids the 'unreachable' error caused by overly restrictive height checks.
        res = reorient(r, held_lid, angle=np.pi/3, pivot=hinge_xyz, keep_above=0.0)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid)

    # --- Phase 3: Place Cube ---
    with step(r, 'place_cube') as s:
        sc = see(r)
        # The open chest interior is identified as a 'tray'.
        chest = sc.find('tray')
        cube_now = sc.get(cube)
        
        if chest is None:
            # Fallback: find block near hinge that isn't the cube.
            chest = sc.find('block', near=hinge_xy, within=0.1, exclude=[cube_now] if cube_now else [])
            if chest is None:
                return s.fail('perception')
        
        if cube_now is None:
            return s.fail('perception')
        
        # Place the cube inside the chest.
        # The floor of the chest is 4mm thick.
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
        # The lid is now tilted and might be seen as a 'block'.
        lid_now = sc.get(lid)
        if lid_now is None:
            # Search for a block near the hinge.
            candidates = sc.all(kind='block', near=hinge_xy, within=0.1)
            for c in candidates:
                # The chest is likely the tray or another block. 
                # The lid is the one that isn't the tray.
                chest_now = sc.find('tray')
                if chest_now is None or c.id != chest_now.id:
                    lid_now = c
                    break
            if lid_now is None:
                return s.fail('perception')
        
        # Grasp the knob again to close the lid.
        dummy_place_close = place_at(lid_now.center, z=0.06)
        held_lid_close, why = pick_for(r, lid_now, dummy_place_close)
        if held_lid_close is None:
            return s.fail(why)
        
        # Swing the lid back to the shut position (angle = 0).
        res = reorient(r, held_lid_close, angle=0, pivot=hinge_xyz, keep_above=0.0)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid_close)

    return None

