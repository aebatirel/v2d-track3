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
        
        # Store initial lid and cube info
        # The knob is at lid.center when shut.
        p_knob_shut = np.r_[lid.center, lid.top]
        
        # Hinge calculation: 
        # The lid's long axis is roughly radial from the arm's base.
        u = radial(p_knob_shut[:2])
        # Knob is 1cm from front edge, length is ~9cm.
        # Hinge is at the back edge.
        dist_knob_to_hinge = lid.length - 0.01
        p_hinge_xy = p_knob_shut[:2] + dist_knob_to_hinge * u
        
        # Open position: knob swings up and back around the hinge.
        # At 90 degrees, knob is directly above the hinge.
        p_knob_open = np.r_[p_hinge_xy, p_knob_shut[2] + dist_knob_to_hinge]
        
        s.note(p_knob_shut=p_knob_shut, p_knob_open=p_knob_open)

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # To avoid 'unreachable' errors with pick_for, we provide a Place 
        # that is guaranteed to be reachable. place_aside finds such a spot.
        dest_dummy = place_aside(r, lid, dist=0.1)
        if dest_dummy is None:
            return s.fail('unreachable')
            
        held_lid, why = pick_for(r, lid, dest_dummy)
        if held_lid is None:
            return s.fail(why)
        
        # Move the knob in a safe arc to open the lid.
        # Lift slightly first to clear the chest rim.
        R_top = topdown_R(0)
        r.move_line(p_knob_shut + np.r_[0, 0, 0.03], R_top, T=1.0)
        # Move to the open position (approx 90 deg).
        r.move_line(p_knob_open, R_top, T=2.0)
        let_go(r, held_lid)

    # 3. Put the cube into the chest
    with step(r, 'place_cube') as s:
        # Re-see the scene to find the interior of the chest.
        sc = see(r)
        # Now the chest should be visible as a tray or a block.
        # The cube is the block we are looking for.
        cube_now = sc.find('block', near=cube.center)
        if cube_now is None:
            return s.fail('perception')
            
        # Find the chest (the other part that isn't the cube).
        # It might be a 'tray' now that the lid is open.
        chest = sc.find('tray')
        if chest is None:
            chest = sc.find('block', exclude=[cube_now])
        
        if chest is None:
            return s.fail('perception')
            
        # Define the destination inside the chest.
        if chest.kind == 'tray':
            dest_cube = place_in(chest, cube_now, floor=0.004)
        else:
            # If seen as a block, use its center (the open top).
            dest_cube = place_at(chest.center, z=0.005)
        
        held_cube, why = pick_for(r, cube_now, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the lid in its open position.
        lid_now = sc.find('lid')
        if lid_now is None:
            # Fallback: search for a block near the expected open position.
            lid_now = sc.find('block', near=p_knob_open)
            
        if lid_now is None:
            return s.fail('perception')
        
        # Use place_aside again to get a reachable grasp.
        dest_dummy_close = place_aside(r, lid_now, dist=0.1)
        if dest_dummy_close is None:
            return s.fail('unreachable')
            
        held_lid_close, why = pick_for(r, lid_now, dest_dummy_close)
        if held_lid_close is None:
            return s.fail(why)
        
        # Move the knob back to the shut position.
        R_top = topdown_R(0)
        # Move slightly away from the open position first to ensure clearance.
        r.move_line(p_knob_open + np.r_[0, 0, 0.02], R_top, T=1.0)
        # Close the lid.
        r.move_line(p_knob_shut, R_top, T=2.0)
        let_go(r, held_lid_close)

    return None
