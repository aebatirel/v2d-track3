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
    # 60 degrees (pi/3) is usually sufficient to clear the cube.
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
        # v_away is the unit vector from front edge to back edge.
        v_away = lid.box.v if np.dot(lid.box.v, lid.center) > 0 else -lid.box.v
        
        # The knob is 1 cm from the front edge.
        # The hinge is at the back top edge of the chest.
        # Distance from knob to hinge = lid_depth - 1cm.
        # lid.box.size[1] is the depth (width in lib61 block terminology for a rect).
        lid_depth = lid.box.size[1]
        dist_knob_to_hinge = lid_depth - 0.01
        hinge_xy = lid.center + dist_knob_to_hinge * v_away
        
        # The hinge is at the top of the chest's walls.
        # When shut, the bottom of the lid plate rests on the walls.
        # The top of the plate is lid.knob.base_top.
        hinge_z = lid.knob.base_top - PLATE_THICKNESS
        hinge_xyz = np.r_[hinge_xy, hinge_z]
        
        s.note(hinge_xyz=hinge_xyz, v_away=v_away, lid_depth=lid_depth)

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Use a place that ensures pick_for targets the knob and considers reach.
        # Reference point for lid is underside middle.
        # Target a height just above the table for the pick.
        dest_pick = place_at(lid.center, z=0.0)
        
        held_lid, why = pick_for(r, lid, dest_pick)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid open about the hinge axis.
        # The wrist pitch axis is square to the arm's vertical plane.
        # If the arm is facing the chest, the wrist pitch axis is parallel to the hinge axis.
        res = reorient(r, held_lid, angle=LID_OPEN_ANGLE, pivot=hinge_xyz)
        if res:
            return s.fail(res)
        
        # Use let_go and home to clear the view.
        let_go(r, held_lid)
        r.home()

    # --- Phase 3: Put the Cube into the Chest ---
    with step(r, 'place_cube') as s:
        sc = see(r)
        # With the lid open, the chest should be identified as a tray.
        chest = sc.find('tray')
        if chest is None:
            # Fallback: chest is the largest block.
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
            # Fallback for block chest.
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
        lid_open = sc.find('lid')
        if lid_open is None:
            # If it's not a 'lid' anymore, it's the block with a knob.
            lid_open = sc.find('block', exclude=[]) 
            if lid_open is None:
                return s.fail('perception')
        
        # To close the lid, we pick the knob again.
        # Use the current knob center from the new look.
        try:
            knob_center = lid_open.center
        except AttributeError:
            return s.fail('perception')
            
        dest_pick_close = place_at(knob_center, z=0.0)
        held_lid, why = pick_for(r, lid_open, dest_pick_close)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid shut back to flat (0.0).
        res = reorient(r, held_lid, angle=LID_CLOSE_ANGLE, pivot=hinge_xyz)
        if res:
            return s.fail(res)
            
        let_go(r, held_lid)
        r.home()

    return None
