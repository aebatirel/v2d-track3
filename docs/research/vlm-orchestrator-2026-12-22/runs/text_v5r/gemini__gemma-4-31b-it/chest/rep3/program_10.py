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
        # The lid's long axis is roughly radial from the arm's base.
        u = radial(p_knob_shut[:2])
        # The knob is 1cm from the lid's front edge. 
        # Distance from knob to hinge is approx lid length - 1cm.
        dist_knob_to_hinge = lid.length - 0.01
        
        # Hinge xy is further from the base than the knob.
        p_hinge_xy = p_knob_shut[:2] + dist_knob_to_hinge * u
        
        # Open position: the knob swings up and back around the hinge.
        # At approx 90 degrees, the knob's xy is the hinge's xy, and z increases.
        p_knob_open = np.r_[p_hinge_xy, p_knob_shut[2] + dist_knob_to_hinge]
        
        s.note(p_knob_shut=p_knob_shut, p_knob_open=p_knob_open)

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # Use a Place with a low hover height to avoid 'unreachable' errors.
        # We only need this to guide pick_for to a good grasp.
        dest_dummy = place_at(p_knob_shut[:2], z=p_knob_shut[2], hover=p_knob_shut[2] + 0.05)
        held_lid, why = pick_for(r, lid, dest_dummy)
        
        if held_lid is None:
            return s.fail(why)
        
        # Move the knob in an approximate arc to open the lid.
        # 1. Lift slightly.
        # 2. Move to the open position.
        R_top = topdown_R(0)
        r.move_line(p_knob_shut + np.r_[0, 0, 0.02], R_top, T=1.0)
        r.move_line(p_knob_open, R_top, T=2.0)
        let_go(r, held_lid)

    # 3. Put the cube into the chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Now that the lid is open, the chest interior should be visible.
        # It might be seen as a 'tray' or a 'block'.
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
            # Fallback if seen as a block; place at its center.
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
        # Find the lid again in its open position.
        lid_now = sc.find('lid') or sc.find('block', near=p_knob_open)
        if lid_now is None:
            return s.fail('perception')
        
        # Grasp the knob in its open position.
        dest_dummy_close = place_at(p_knob_open[:2], z=p_knob_open[2], hover=p_knob_open[2] + 0.05)
        held_lid_close, why = pick_for(r, lid_now, dest_dummy_close)
        
        if held_lid_close is None:
            return s.fail(why)
        
        # Move the knob back to the shut position.
        R_top = topdown_R(0)
        r.move_line(p_knob_shut, R_top, T=2.0)
        let_go(r, held_lid_close)

    return None
