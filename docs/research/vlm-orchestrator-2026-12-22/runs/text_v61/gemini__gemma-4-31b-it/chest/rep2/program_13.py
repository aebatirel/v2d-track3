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
    
    # The lid swings 'up and back' (away from the base).
    # According to reorient: angle > 0 turns the top towards the base.
    # To swing the lid back (away from the base), we need a negative angle.
    LID_OPEN_ANGLE = -np.pi / 2  # -90 degrees to ensure it's well open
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
            
        # The chest faces the arm. 
        # lid.box.size is (length, width) with length >= width.
        # For the chest lid, length is the side-to-side width (~9cm), width is the depth (~6cm).
        # lid.box.v is the unit vector along the width (depth axis).
        # The chest's front faces the base, so the back (hinge) is away from the base.
        v_away = lid.box.v if np.dot(lid.box.v, lid.center) > 0 else -lid.box.v
        
        # Hinge is along the back top edge.
        lid_depth = lid.box.size[1]
        hinge_xy = lid.center + (lid_depth / 2.0) * v_away
        
        # The hinge is at the top of the chest's walls.
        # When shut, the lid plate's underside is at the wall height.
        # lid.knob.base_top is the top of the lid plate.
        hinge_z = lid.knob.base_top - PLATE_THICKNESS
        hinge_xyz = np.r_[hinge_xy, hinge_z]
        
        s.note(hinge_xyz=hinge_xyz, v_away=v_away, lid_depth=lid_depth)

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Pick the lid by its knob.
        knob_xy = lid.knob.center if lid.knob else lid.center
        dest_pick = place_at(knob_xy, z=0.0)
        
        held_lid, why = pick_for(r, lid, dest_pick)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid open about the hinge axis.
        # Negative angle swings the knob away from the base.
        res = reorient(r, held_lid, angle=LID_OPEN_ANGLE, pivot=hinge_xyz)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid)
        r.home()

    # --- Phase 3: Put the Cube into the Chest ---
    with step(r, 'place_cube') as s:
        sc = see(r)
        # With the lid open, the chest should be identified as a tray.
        chest = sc.find('tray')
        if chest is None:
            # Fallback: the chest might still be seen as a block.
            # Find the block that is NOT the cube.
            blocks = sc.all(kind='block')
            if blocks and len(blocks) >= 2:
                # The chest is significantly larger than the cube.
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
        # Re-find the lid. It might still be seen as a 'lid' or a 'block'.
        lid_open = sc.find('lid')
        if lid_open is None:
            # Look for a block near where the lid was.
            lid_open = sc.find('block', near=hinge_xy)
            if lid_open is None:
                return s.fail('perception')
        
        # To close the lid, pick the knob again.
        if hasattr(lid_open, 'knob') and lid_open.knob:
            knob_xy_open = lid_open.knob.center
        else:
            # If seen as block, the knob is just a point on the surface.
            # Use center as a guess or look for a small block on top.
            knob_xy_open = lid_open.center
            
        dest_pick_close = place_at(knob_xy_open, z=0.0)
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

