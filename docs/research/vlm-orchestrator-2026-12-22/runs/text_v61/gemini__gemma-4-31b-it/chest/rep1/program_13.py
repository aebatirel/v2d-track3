from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    1. Identify the chest, the lid, and the cube.
    2. Open the lid by grasping the knob and swinging it up and back.
    3. Place the cube inside the open chest.
    4. Close the lid.
    """

    # --- Phase 1: Initial Perception ---
    with step(r, 'initial_perception') as s:
        sc = see(r)
        # The lid is typically identified as a 'lid' (knob + plate).
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The cube is a small block.
        all_blocks = sc.all(kind='block')
        # Exclude the lid if it's seen as a block.
        blocks_excluding_lid = [b for b in all_blocks if b.id != lid.id]
        if not blocks_excluding_lid:
            return s.fail('perception')
        # The cube is the smallest block.
        cube = min(blocks_excluding_lid, key=lambda b: b.length * b.width)
        
        # Hinge Calculation:
        # lid.center is the knob centre.
        # The lid's short side (lid.width) is the chest's depth.
        depth = lid.width
        
        # depth_axis: unit vector from front to back.
        depth_axis = lid.normal if lid.normal is not None else None
        if depth_axis is None:
            depth_axis = lid.center / (np.linalg.norm(lid.center) + 1e-6)
        else:
            # Ensure it points away from the arm's base.
            if np.dot(depth_axis, lid.center) < 0:
                depth_axis = -depth_axis
        
        # Knob is 1 cm from front edge; hinge is at the back edge.
        # Distance from knob to hinge is approximately depth - 1 cm.
        hinge_xy = lid.center + (depth - 0.01) * depth_axis
        # Hinge height is the lid's plate top.
        hinge_z = lid.knob.base_top if lid.knob else 0.04
        hinge_xyz = np.r_[hinge_xy, hinge_z]
        
        s.note(u_depth=depth_axis, hinge_xyz=hinge_xyz, depth=depth)

    # --- Phase 2: Open Lid ---
    with step(r, 'open_lid') as s:
        # Use a high dummy place to ensure a good top-down grasp on the knob.
        dummy_place = place_at(lid.center, z=0.08)
        
        held_lid, why = pick_for(r, lid, dummy_place)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open. Use a slightly smaller angle (45 deg) to improve reachability.
        # pivot=hinge_xyz ensures rotation around the back edge.
        angle_open = np.radians(45)
        res = reorient(r, held_lid, angle=angle_open, pivot=hinge_xyz, keep_above=-0.01)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid)

    # --- Phase 3: Place Cube ---
    with step(r, 'place_cube') as s:
        sc = see(r)
        # The open chest interior is typically seen as a 'tray'.
        chest = sc.find('tray')
        cube_now = sc.get(cube)
        
        if chest is None:
            # Fallback: identify chest as the largest block near the hinge.
            candidates = sc.all(kind='block', near=hinge_xy, within=0.1)
            if not candidates:
                return s.fail('perception')
            chest = max(candidates, key=lambda b: b.length * b.width)
        
        if cube_now is None:
            return s.fail('perception')
        
        # Place the cube inside the chest. Floor height is 4mm.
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
        # The lid is now tilted and might be seen as a 'block' or still a 'lid'.
        lid_now = sc.find('lid')
        if lid_now is None:
            # Find the block near the hinge that isn't the chest.
            chest_now = sc.find('tray')
            candidates = sc.all(kind='block', near=hinge_xy, within=0.1)
            for c in candidates:
                if chest_now is None or c.id != chest_now.id:
                    lid_now = c
                    break
            if lid_now is None:
                return s.fail('perception')
        
        # Grasp the knob again to close.
        dummy_place_close = place_at(lid_now.center, z=0.08)
        held_lid_close, why = pick_for(r, lid_now, dummy_place_close)
        if held_lid_close is None:
            return s.fail(why)
        
        # Swing the lid back to shut (angle = 0).
        res = reorient(r, held_lid_close, angle=0, pivot=hinge_xyz, keep_above=-0.01)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid_close)

    return None
