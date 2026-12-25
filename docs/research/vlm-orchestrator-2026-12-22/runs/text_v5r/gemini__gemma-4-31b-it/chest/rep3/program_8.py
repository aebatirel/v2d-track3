from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    1. Open the hinged lid by its knob.
    2. Place the cube inside the chest.
    3. Close the lid.
    """

    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
        
        # Coordinates for the knob when shut
        p_knob_shut = np.r_[lid.knob.center, lid.knob.top]
        u = radial(p_knob_shut[:2])
        # Hinge is at the back. Knob is ~1cm from front edge.
        # Lid length is approx 8-9cm.
        dist_knob_to_hinge = lid.length - 0.01
        p_hinge = p_knob_shut - dist_knob_to_hinge * np.r_[u, 0]
        # Open position: swing knob up and back (approx 90 deg)
        p_knob_open = p_hinge + np.r_[0, 0, dist_knob_to_hinge]
        
        s.note(p_knob_shut=p_knob_shut, p_knob_open=p_knob_open, u=u)

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # pick_for requires a Place. To avoid "too close" reachability issues,
        # we use a higher hover height.
        dest_dummy = place_at(p_knob_shut[:2], z=p_knob_shut[2], hover=0.15)
        held_lid, why = pick_for(r, lid, dest_dummy)
        
        if held_lid is None:
            # Fallback to basic pick if pick_for is too strict
            held_lid = pick(r, lid)
            if held_lid is None:
                return s.fail('grasp_miss')
            R = topdown_R(lid.az)
        else:
            R = held_lid.plan.R
        
        # Move the knob in an arc towards the open position
        r.move_line(p_knob_open, R, T=2.0)
        let_go(r, held_lid)

    # 3. Put the cube into the chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Now that the lid is open, the chest should be seen as a 'tray' or 'block'
        tray = sc.find('tray')
        cube_now = sc.find('block', near=cube.center)
        
        if cube_now is None:
            return s.fail('perception')
        
        if tray is None:
            # Chest might be seen as a block; find the one that isn't the cube
            tray = sc.find('block', exclude=[cube_now])
            if tray is None:
                return s.fail('perception')
        
        # If it's a tray, use place_in. Otherwise, place_at the center.
        if tray.kind == 'tray':
            dest_cube = place_in(tray, cube_now, floor=0.004)
        else:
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
        # Find the lid again (it might have changed identity or kind)
        lid_now = sc.find('lid') or sc.find('block', near=p_knob_open)
        if lid_now is None:
            return s.fail('perception')
        
        # Use a dummy place to get a valid grasp
        dest_dummy = place_at(p_knob_shut[:2], z=p_knob_shut[2], hover=0.15)
        held_lid, why = pick_for(r, lid_now, dest_dummy)
        
        if held_lid is None:
            held_lid = pick(r, lid_now)
            if held_lid is None:
                return s.fail('grasp_miss')
            R = topdown_R(lid_now.az if lid_now.az is not None else 0.0)
        else:
            R = held_lid.plan.R
        
        # Move the knob back to the shut position
        r.move_line(p_knob_shut, R, T=2.0)
        let_go(r, held_lid)

    return None
