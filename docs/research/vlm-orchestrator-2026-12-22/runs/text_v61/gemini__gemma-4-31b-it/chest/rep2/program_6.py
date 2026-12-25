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
    CHEST_FLOOR = 0.004  # Wall/floor thickness
    # Lid swings "up and back". Positive reorient angle turns the part's top towards the base.
    # To swing the lid back (away from the base), we need a negative angle.
    LID_OPEN_ANGLE = -1.6  # approx -92 degrees, enough to clear the opening
    LID_CLOSE_ANGLE = 0.0

    # 1. Open the lid
    with step(r, 'perception_init') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')

    # Calculate hinge position. 
    # lid.center for kind='lid' is the knob center.
    # lid.box.size is (length, width) where length is the chest's width (long side).
    # The knob is 1 cm from the front edge.
    depth = lid.box.size[1]
    dist_knob_to_hinge = depth - 0.01
    
    # v_away is the unit vector from the front face to the back face.
    # The chest's front faces the robot base, so v_away is roughly in the direction of lid.center.
    v_away = lid.normal if np.dot(lid.normal, lid.center) > 0 else -lid.normal
    
    hinge_xy = lid.center + dist_knob_to_hinge * v_away
    hinge_z = lid.knob.base_top # The plate's top height where the hinge is
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    with step(r, 'open_lid') as s:
        # Use a dummy place to get a grasp on the knob that allows the swing.
        # We lift it slightly to ensure the robot doesn't collide while initializing.
        dest_dummy = place_at(lid.center, z=0.05)
        held_lid, why = pick_for(r, lid, dest_dummy)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid open about the hinge axis.
        res = reorient(r, held_lid, angle=LID_OPEN_ANGLE, pivot=hinge_xyz)
        if res:
            # If reorient fails, it usually returns a 'Why' (unreachable/dropped)
            return s.fail(res)
        
        # let_go in v61 typically rises and folds the arm.
        let_go(r, held_lid)
        r.home() # Ensure arm is fully out of the way for next look

    # 2. Put the cube into the chest
    with step(r, 'place_cube') as s:
        # After opening the lid, the chest's interior is visible, making it a 'tray'.
        sc = see(r)
        chest = sc.find('tray')
        if chest is None:
            # Fallback: if not a tray, find the block that isn't the cube.
            blocks = sc.all(kind='block')
            if blocks and len(blocks) >= 2:
                # The larger block is likely the chest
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
        
        # Use a dummy place to plan the grasp on the knob.
        dest_dummy = place_at(lid.center, z=0.05)
        held_lid, why = pick_for(r, lid, dest_dummy)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid shut.
        res = reorient(r, held_lid, angle=LID_CLOSE_ANGLE, pivot=hinge_xyz)
        if res:
            return s.fail(res)
            
        let_go(r, held_lid)
        r.home()

    return None

