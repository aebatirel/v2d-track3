from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    Sequence:
    1. Open the hinged lid by its knob.
    2. Place the cube inside the chest.
    3. Close the lid.
    """

    # 1. Initial Perception
    with step(r, 'initial_perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
        
        # Coordinates for the knob when shut
        p_knob_shut = np.r_[lid.knob.center, lid.knob.top]
        
        # The chest front faces the base. The hinge is at the back.
        # The lid's long axis is approx radial from the arm's base.
        u = radial(p_knob_shut[:2])
        dist_knob_to_hinge = lid.length - 0.01
        
        # Hinge xy is further from the base than the knob.
        p_hinge_xy = p_knob_shut[:2] + dist_knob_to_hinge * u
        
        # Open position: the knob swings up and back. 
        # At 90 degrees, the knob's xy is the hinge's xy, and z increases by the distance.
        p_knob_open = np.r_[p_hinge_xy, p_knob_shut[2] + dist_knob_to_hinge]
        
        s.note(p_knob_shut=p_knob_shut, p_knob_open=p_knob_open)

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # Use a simple reachable place to get a grasp on the knob.
        # We don't use put(), so the place only guides the pick_for grasp selection.
        dest_dummy = place_at(p_knob_shut[:2], z=0.1, hover=0.2)
        held_lid, why = pick_for(r, lid, dest_dummy)
        
        if held_lid is None:
            return s.fail(why)
        
        # Move the knob in an arc (approximated by a move_line to the open pose)
        # The knob is a ball, so we can use a top-down orientation.
        R_top = topdown_R(0)
        r.move_line(p_knob_open, R_top, T=2.0)
        let_go(r, held_lid)

    # 3. Put the cube into the chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Now that the lid is open, the chest should be seen as a 'tray' or 'block'.
        tray = sc.find('tray')
        cube_now = sc.find('block', near=cube.center)
        
        if cube_now is None:
            return s.fail('perception')
        
        if tray is None:
            # The chest might be seen as a block; find the one that isn't the cube.
            tray = sc.find('block', exclude=[cube_now])
            if tray is None:
                return s.fail('perception')
        
        # Define the destination inside the chest.
        if tray.kind == 'tray':
            dest_cube = place_in(tray, cube_now, floor=0.004)
        else:
            # Fallback if it's seen as a block.
            dest_cube = place_at(tray.center, z=0.005)
        
        held_cube, why = pick_for(r, cube_now, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the lid again (it might be seen as a block now that it's open).
        lid_now = sc.find('lid') or sc.find('block', near=p_knob_open)
        if lid_now is None:
            return s.fail('perception')
        
        # Grasp the knob in its open position.
        # We use a simple reachable place to guide the grasp.
        dest_dummy_close = place_at(p_knob_open[:2], z=0.1, hover=0.2)
        held_lid_close, why = pick_for(r, lid_now, dest_dummy_close)
        
        if held_lid_close is None:
            return s.fail(why)
        
        # Move the knob back to the shut position.
        R_top = topdown_R(0)
        r.move_line(p_knob_shut, R_top, T=2.0)
        let_go(r, held_lid_close)

    return None
