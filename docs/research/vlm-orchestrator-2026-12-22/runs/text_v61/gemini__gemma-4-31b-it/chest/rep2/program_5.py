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
    CHEST_FLOOR = 0.004  # Floor thickness
    # Lid swings "up and back". Positive reorient angle turns top towards base.
    # Since the knob is in front of the hinge, we need a negative angle to move it back.
    LID_OPEN_ANGLE = -1.6 # approx 91 degrees
    LID_CLOSE_ANGLE = 0.0

    # 1. Open the lid
    with step(r, 'perception_init') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')

    # Calculate hinge position based on lid geometry
    # The lid's box.v is the axis across the depth. 
    # Chest front faces the robot, so hinge (back) is in the direction of lid.center.
    v_away = lid.box.v if np.dot(lid.box.v, lid.center) > 0 else -lid.box.v
    hinge_xy = lid.center + (lid.box.width / 2.0) * v_away
    # Hinge height is the top of the chest walls (the plate's top)
    hinge_z = lid.knob.base_top
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    with step(r, 'open_lid') as s:
        # We pick the lid for a dummy place to plan a grasp that allows the swing
        # Reorient requires the part to be lifted clear.
        dest_dummy = place_at(lid.center, z=0.05)
        held_lid, why = pick_for(r, lid, dest_dummy)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid open about the hinge axis.
        res = reorient(r, held_lid, angle=LID_OPEN_ANGLE, pivot=hinge_xyz)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid)

    # 2. Put the cube into the chest
    with step(r, 'place_cube') as s:
        # After opening the lid, the chest's hollow interior makes it a 'tray'.
        sc = see(r)
        chest = sc.find('tray')
        if chest is None:
            # Fallback: find the block that is not the cube
            # In some cases, the chest might be seen as a block if it's very small.
            # But for this task, 'tray' is the expected kind for an open chest.
            return s.fail('perception')
        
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

    # 3. Close the lid
    with step(r, 'close_lid') as s:
        # Find the open lid.
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Use the same hinge position (it's fixed).
        dest_dummy = place_at(lid.center, z=0.05)
        held_lid, why = pick_for(r, lid, dest_dummy)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid shut.
        res = reorient(r, held_lid, angle=LID_CLOSE_ANGLE, pivot=hinge_xyz)
        if res:
            return s.fail(res)
            
        let_go(r, held_lid)

    return None

