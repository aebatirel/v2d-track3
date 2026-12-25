from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    Steps:
    1. Open the hinged lid of the chest by its knob.
    2. Put the cube that lies on the table into the chest.
    3. Swing the lid shut.
    """
    
    # Constants from task description
    CHEST_FLOOR = 0.004  # Walls and floor are 4mm thick
    PLATE_THICKNESS = 0.004
    # Lid swings 'up and back' (away from the base). 
    # A rotation that moves the top surface of the lid to face the robot is positive.
    # We use 60 degrees (pi/3) instead of 90 to increase reachability.
    LID_OPEN_ANGLE = np.pi / 3 
    LID_CLOSE_ANGLE = 0.0

    # --- Phase 1: Perception and Lid Geometry ---
    with step(r, 'perception_init') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')
        
        if lid.box is None:
            return s.fail('perception')
            
        # The chest faces the arm, so the depth axis (v) points away from the base.
        # lid.box.size is (length, width), where width is the depth.
        v_away = lid.box.v if np.dot(lid.box.v, lid.center) > 0 else -lid.box.v
        
        # The hinge is at the back top edge of the chest.
        # lid.center is the knob center.
        # The lid's width (depth) is lid.box.size[1].
        # The distance from the knob to the hinge is (depth - 1cm).
        # However, we can calculate the hinge by going from the lid center 
        # (approx middle of lid) to the back edge.
        # The lid overhangs the chest by 3mm. 
        # The back edge of the lid is the hinge line.
        hinge_xy = lid.center + (lid.box.size[1] / 2) * v_away
        # The hinge is at the top of the chest walls.
        hinge_z = lid.knob.base_top
        hinge_xyz = np.r_[hinge_xy, hinge_z]
        
        s.note(hinge_xyz=hinge_xyz, v_away=v_away)

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Reference point for a lid is the middle of the plate's underside.
        # Underside height = base_top - thickness.
        ref_z = lid.knob.base_top - PLATE_THICKNESS
        dest_pick = place_at(lid.center, z=ref_z)
        
        held_lid, why = pick_for(r, lid, dest_pick)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid open about the hinge axis.
        res = reorient(r, held_lid, angle=LID_OPEN_ANGLE, pivot=hinge_xyz)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid)
        r.home()

    # --- Phase 3: Put the Cube into the Chest ---
    with step(r, 'place_cube') as s:
        sc = see(r)
        # With the lid open, the chest is likely seen as a tray.
        chest = sc.find('tray')
        if chest is None:
            # Fallback: the chest is a large block.
            blocks = sc.all(kind='block')
            if blocks and len(blocks) >= 2:
                blocks_sorted = sorted(blocks, key=lambda b: b.length, reverse=True)
                chest = blocks_sorted[0]
                cube = blocks_sorted[1]
            else:
                return s.fail('perception')
        else:
            cube = sc.find('block', exclude=[chest])
            if cube is None:
                return s.fail('perception')
        
        # Place cube inside the chest.
        if chest.kind == 'tray':
            dest_cube = place_in(chest, cube, floor=CHEST_FLOOR)
        else:
            # If it's a block, use place_at to target the center and the floor.
            dest_cube = place_at(chest.center, z=CHEST_FLOOR)
            
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why_put = put(r, held_cube, dest_cube)
        if why_put:
            return s.fail(why_put)

    # --- Phase 4: Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Re-find the lid (it's now open).
        lid = sc.find('lid')
        if lid is None:
            # Try to find as block if kind changed.
            lid = sc.find('block', exclude=[]) # Usually the largest remaining block.
            if lid is None:
                return s.fail('perception')
        
        # We assume it's still a lid for the sake of the reference point.
        # Use the same logic for the reference point as before.
        # If it's a block now, we use a generic height.
        try:
            ref_z_close = lid.knob.base_top - PLATE_THICKNESS
        except AttributeError:
            ref_z_close = lid.top - 0.02 # Generic guess if not 'lid' kind
            
        dest_pick_close = place_at(lid.center, z=ref_z_close)
        held_lid, why = pick_for(r, lid, dest_pick_close)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid shut back to flat (0.0).
        res = reorient(r, held_lid, angle=LID_CLOSE_ANGLE, pivot=hinge_xyz)
        if res:
            return s.fail(res)
            
        let_go(r, held_lid)
        r.home()

    return None
