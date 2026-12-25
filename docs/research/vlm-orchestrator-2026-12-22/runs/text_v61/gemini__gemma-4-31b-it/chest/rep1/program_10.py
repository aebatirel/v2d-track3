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
        # The cube is the smaller block lying on the table.
        all_blocks = sc.all(kind='block')
        blocks_excluding_lid = [b for b in all_blocks if b.id != lid.id]
        
        if not blocks_excluding_lid:
            return s.fail('perception')
        
        # The cube is the smallest block.
        cube = min(blocks_excluding_lid, key=lambda b: b.length * b.width)
        
        # Calculate the hinge position.
        # The chest front faces the robot base.
        # lid.box.v is the unit vector across the width (the depth dimension).
        # The hinge is at the back edge (farthest from the base).
        vec_to_lid = lid.center / (np.linalg.norm(lid.center) + 1e-6)
        # depth_axis points from front to back.
        depth_axis = lid.box.v if np.dot(lid.box.v, vec_to_lid) > 0 else -lid.box.v
        
        # Lid is approx 6-9 cm deep. Hinge is at the back edge.
        depth = lid.box.size[1] # size is (length, width), length >= width. depth is width.
        hinge_xy = lid.center + (depth / 2.0) * depth_axis
        
        s.note(u_depth=depth_axis, hinge_xy=hinge_xy, depth=depth)

    # --- Phase 2: Open Lid ---
    with step(r, 'open_lid') as s:
        # Plan a grasp for the lid (which is primarily its knob).
        # dummy_place allows pick_for to plan a suitable top-down grasp.
        dummy_place = place_at(lid.center, z=0.05)
        
        held_lid, why = pick_for(r, lid, dummy_place)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open. Pivot is at the hinge.
        # angle = pi/2 pitches the hand to be horizontal pointing away from the base.
        # This lifts the lid up and back from the shut position (0).
        res = reorient(r, held_lid, angle=np.pi/2, pivot=hinge_xy, keep_above=0.02)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid)

    # --- Phase 3: Place Cube ---
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Once open, the chest interior is visible; it should be identified as a 'tray'.
        chest = sc.find('tray')
        cube_now = sc.get(cube)
        
        if chest is None:
            # Fallback: search for a block near the original lid position.
            chest = sc.find('block', near=lid.center, within=0.1, exclude=[cube_now] if cube_now else [])
            if chest is None:
                return s.fail('perception')
        
        if cube_now is None:
            return s.fail('perception')
        
        # Place the cube inside the chest. 
        # Chest floor is 4mm thick.
        try:
            # Use the helper for trays.
            dest_cube = place_in(chest, cube_now, floor=0.004)
        except (ValueError, TypeError):
            # Fallback to a simple placement at the chest's center.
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
        # The lid is now tilted. It might be seen as a 'block' instead of a 'lid'.
        lid_now = sc.get(lid)
        if lid_now is None:
            # Search for the part near the hinge that isn't the chest or the cube.
            chest_now = sc.find('tray') or sc.find('block', near=lid.center, within=0.05)
            candidates = sc.all(kind='block', near=hinge_xy, within=0.1)
            
            # Filter out the chest and the cube to find the lid.
            lid_now = None
            for c in candidates:
                if c.id != chest_now.id if chest_now else True:
                    # Ensure it's not the cube (which is now inside the chest).
                    if cube_now and c.id != cube_now.id:
                        lid_now = c
                        break
            
            if lid_now is None:
                return s.fail('perception')
        
        # Grasp the knob of the open lid.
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

