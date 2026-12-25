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
        
        # Calculate knob and hinge positions
        # Lid is shut; reference point is center of underside.
        p_knob_shut = np.r_[lid.knob['center'], lid.knob['top']]
        u = radial(lid.center)
        # Knob is 1cm from front edge, lid is length long.
        # radius is distance from knob to hinge (back edge).
        radius = lid.length - 0.01
        p_hinge_xy = p_knob_shut[:2] + radius * u
        # Open position: knob swings up and back (approx 90 deg).
        p_knob_open = np.r_[p_hinge_xy, p_knob_shut[2] + radius]
        
        s.note(p_knob_shut=p_knob_shut, p_knob_open=p_knob_open)

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # We want a grasp that can reach the shut position and the open position.
        # Using a Place at the open position to help pick_for choose a grasp.
        dest_open = place_at(p_knob_open[:2], z=p_knob_open[2])
        held_lid, why = pick_for(r, lid, dest_open)
        if held_lid is None:
            # Fallback to a simple reachable place
            dest_dummy = place_aside(r, lid, dist=0.1)
            if dest_dummy is None: return s.fail('unreachable')
            held_lid, why = pick_for(r, lid, dest_dummy)
            if held_lid is None: return s.fail(why)
        
        # Calculate TCP offset from the knob
        tcp_now = r.tcp()
        offset = tcp_now - p_knob_shut
        
        # Move the knob in a safe arc to open
        # Lift slightly to clear
        r.move_line(p_knob_shut + np.r_[0, 0, 0.02] + offset, topdown_R(0), T=1.0)
        # Move to open position
        r.move_line(p_knob_open + offset, topdown_R(0), T=2.0)
        let_go(r, held_lid)

    # 3. Put the cube into the chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Chest might be seen as a tray now.
        chest = sc.find('tray')
        if chest is None:
            # If not tray, find the block that isn't the cube.
            cube_now = sc.find('block', near=cube.center)
            if cube_now is None: return s.fail('perception')
            chest = sc.find('block', exclude=[cube_now])
        
        if chest is None:
            return s.fail('perception')
            
        cube_now = sc.find('block', near=cube.center)
        if cube_now is None: return s.fail('perception')
        
        # Destination inside the chest
        if chest.kind == 'tray':
            dest_cube = place_in(chest, cube_now, floor=0.004)
        else:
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
        # Lid is now open, likely seen as a 'block'.
        lid_now = sc.find('block', near=p_knob_open[:2])
        if lid_now is None:
            lid_now = sc.find('block', exclude=[]) # last resort
            if lid_now is None: return s.fail('perception')
        
        # Find the knob on the open lid
        knobs = protrusions(lid_now)
        if not knobs:
            # If no protrusions, assume the center is the grab point
            p_knob_now = lid_now.center
        else:
            p_knob_now = knobs[0].xyz
            
        # Pick the lid: we need to reach the shut position
        dest_shut = place_at(p_knob_shut[:2], z=p_knob_shut[2])
        held_lid_close, why = pick_for(r, lid_now, dest_shut)
        if held_lid_close is None:
            # Fallback: just try to pick it where it is
            dest_dummy = place_aside(r, lid_now, dist=0.1)
            if dest_dummy is None: return s.fail('unreachable')
            held_lid_close, why = pick_for(r, lid_now, dest_dummy)
            if held_lid_close is None: return s.fail(why)
        
        # Calculate TCP offset
        tcp_now = r.tcp()
        # Use the actual perceived knob position to calculate current offset
        # If we used protrusions, p_knob_now is the knob center.
        # Otherwise, it's the block center.
        offset = tcp_now - p_knob_now
        
        # Move the knob back to shut position
        r.move_line(p_knob_open + np.r_[0, 0, 0.02] + offset, topdown_R(0), T=1.0)
        r.move_line(p_knob_shut + offset, topdown_R(0), T=2.0)
        let_go(r, held_lid_close)

    return None
