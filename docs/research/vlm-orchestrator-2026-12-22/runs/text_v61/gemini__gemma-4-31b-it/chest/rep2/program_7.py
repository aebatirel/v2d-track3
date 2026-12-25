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
    # Lid swings "up and back". To swing the lid back (away from the base), we need a negative angle.
    # -1.1 radians is about 63 degrees, enough to clear a 2.4cm cube.
    LID_OPEN_ANGLE = -1.1 
    LID_CLOSE_ANGLE = 0.0

    # 1. Open the lid
    with step(r, 'perception_init') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')

    #lid.center is the knob center. lid.width is the depth of the lid (short side).
    depth = lid.width
    dist_knob_to_hinge = depth - 0.01
    
    # v_away is the unit vector from the front face to the back face.
    # The chest's front faces the base, so v_away points away from the base.
    v_away = lid.normal if np.dot(lid.normal, lid.center) > 0 else -lid.normal
    
    hinge_xy = lid.center + dist_knob_to_hinge * v_away
    hinge_z = lid.knob.base_top # The plate's top height where the hinge is
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    with step(r, 'open_lid') as s:
        # Plan a grasp that considers the open position to improve reachability.
        # alpha is the positive angle of opening.
        alpha = -LID_OPEN_ANGLE
        open_knob_xy = hinge_xy - (dist_knob_to_hinge * np.cos(alpha)) * v_away
        open_knob_z = hinge_z + (dist_knob_to_hinge * np.sin(alpha))
        
        # Use the open position as the target Place to inform pick_for's grasp choice.
        dest_open = place_at(open_knob_xy, z=open_knob_z)
        held_lid, why = pick_for(r, lid, dest_open)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid open about the hinge axis.
        # We use a slightly smaller angle if -1.1 is still problematic, but let's try this.
        res = reorient(r, held_lid, angle=LID_OPEN_ANGLE, pivot=hinge_xyz)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid)
        r.home()

    # 2. Put the cube into the chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Once the lid is open, the chest is usually seen as a tray.
        chest = sc.find('tray')
        if chest is None:
            # Fallback: identify the largest block as the chest.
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
        
        # For closing, we plan the grasp based on the closed position (lid.center at start).
        # Since we have the current lid.center from the look, we use it.
        # But we want to ensure the grasp is valid for the return arc.
        dest_closed = place_at(lid.center, z=lid.top) # just a dummy high place
        held_lid, why = pick_for(r, lid, dest_closed)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid shut.
        res = reorient(r, held_lid, angle=LID_CLOSE_ANGLE, pivot=hinge_xyz)
        if res:
            return s.fail(res)
            
        let_go(r, held_lid)
        r.home()

    return None

