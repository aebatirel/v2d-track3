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
    # In reorient, positive angle turns the top towards the base.
    # The lid swings "up and back" (away from the base), so the wrist must pitch "down" (pointing away).
    # According to API: "pi/2 = the hand horizontal, pointing away from the base".
    # This pitch results in the held part (below the hand) moving up and away.
    LID_OPEN_ANGLE = np.pi / 2 
    LID_CLOSE_ANGLE = 0.0

    # --- Phase 1: Perception and Lid Geometry ---
    with step(r, 'perception_init') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')
        
        # The lid is a rectangular plate. 
        # lid.box.size[0] is the length (chest width), lid.box.size[1] is the width (chest depth).
        # lid.box.v is the unit vector along the depth axis.
        if lid.box is None:
            return s.fail('perception')
            
        # The chest faces the arm, so the depth axis (v) should point away from the base.
        v_away = lid.box.v if np.dot(lid.box.v, lid.center) > 0 else -lid.box.v
        
        # The hinge is at the back top edge of the chest.
        # The center of the lid is the middle of the plate.
        hinge_xy = lid.center + (lid.box.size[1] / 2) * v_away
        # Use the plate's top height as the hinge z.
        hinge_z = lid.knob.base_top
        hinge_xyz = np.r_[hinge_xy, hinge_z]
        
        s.note(hinge_xyz=hinge_xyz, v_away=v_away)

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # We need a grasp on the knob. We use a simple place_at as a hint for pick_for.
        dest_pick = place_at(lid.center, z=lid.top)
        held_lid, why = pick_for(r, lid, dest_pick)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid open about the hinge axis.
        # The distance from knob to hinge is (depth - 1cm), but reorient(pivot=...) 
        # handles the arc automatically regardless of where the TCP is relative to the pivot.
        res = reorient(r, held_lid, angle=LID_OPEN_ANGLE, pivot=hinge_xyz)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid)
        r.home()

    # --- Phase 3: Put the Cube into the Chest ---
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Once the lid is open, the chest's interior is visible and seen as a 'tray'.
        chest = sc.find('tray')
        if chest is None:
            # Fallback: look for the largest block that isn't the cube.
            blocks = sc.all(kind='block')
            if blocks and len(blocks) >= 2:
                # The chest is a large block; the cube is a small block.
                blocks_sorted = sorted(blocks, key=lambda b: b.length, reverse=True)
                chest = blocks_sorted[0]
                cube = blocks_sorted[1]
            else:
                return s.fail('perception')
        else:
            # Ensure we have the cube and it's not the chest.
            cube = sc.find('block', exclude=[chest])
            if cube is None:
                return s.fail('perception')
        
        # Place cube inside the chest.
        dest_cube = place_in(chest, cube, floor=CHEST_FLOOR)
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why_put = put(r, held_cube, dest_cube)
        if why_put:
            return s.fail(why_put)

    # --- Phase 4: Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The lid is now open. We pick it at its current location.
        # The center of the lid has moved in an arc, but see(r) gives the current center.
        dest_pick_close = place_at(lid.center, z=lid.top)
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
