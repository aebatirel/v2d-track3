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
    # Lid swings "up and back". To swing the lid away from the base, we use a negative angle.
    # 90 degrees is typically enough to clear the cube.
    LID_OPEN_ANGLE = -np.pi / 2 
    LID_CLOSE_ANGLE = 0.0

    # 1. Open the lid
    with step(r, 'perception_init') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')

    # Geometry: Lid.width is the depth of the chest. 
    # The knob is 1cm from the front edge.
    # The hinge is at the back edge.
    depth = lid.width
    dist_knob_to_hinge = depth - 0.01
    
    # v_away is the unit vector from the front face to the back face.
    # Since the chest faces the base, v_away is the direction from the base to the chest.
    v_away = lid.normal if np.dot(lid.normal, lid.center) > 0 else -lid.normal
    
    hinge_xy = lid.center + dist_knob_to_hinge * v_away
    hinge_z = lid.knob.base_top # The plate's top height where the hinge is
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    with step(r, 'open_lid') as s:
        # To avoid 'later_unreachable' errors, we pick the lid based on its current position.
        # reorient() will handle the reachability of the actual arc.
        dest_pick = place_at(lid.center, z=lid.top)
        held_lid, why = pick_for(r, lid, dest_pick)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid open about the hinge axis.
        res = reorient(r, held_lid, angle=LID_OPEN_ANGLE, pivot=hinge_xyz)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid)
        r.home()

    # 2. Put the cube into the chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Once the lid is open, the chest is recognized as a tray.
        chest = sc.find('tray')
        if chest is None:
            # Fallback: look for the largest block that isn't the cube.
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
        dest_cube = place_in(chest, cube, floor=CHEST_FLOOR)
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why_put = put(r, held_cube, dest_cube)
        if why_put:
            return s.fail(why_put)

    # 3. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Again, pick the lid based on its current (open) position.
        dest_pick_close = place_at(lid.center, z=lid.top)
        held_lid, why = pick_for(r, lid, dest_pick_close)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid shut.
        res = reorient(r, held_lid, angle=LID_CLOSE_ANGLE, pivot=hinge_xyz)
        if res:
            return s.fail(res)
            
        let_go(r, held_lid)
        r.home()

    return None
