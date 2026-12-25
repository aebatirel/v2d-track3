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
    with step(r, 'initial_perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
        
        # The knob is the reference point for 'lid'
        p_knob_shut = np.r_[lid.center, lid.top]
        u = radial(lid.center)
        # Knob is 1cm from the front edge. Lid is length long.
        # Hinge is at the back edge.
        dist_knob_to_hinge = lid.length - 0.01
        p_hinge = p_knob_shut + dist_knob_to_hinge * np.r_[u, 0]
        
        s.note(p_knob_shut=p_knob_shut, p_hinge=p_hinge)

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # Plan a grasp for the knob that is reachable both when shut and when open.
        # We use a dummy place at the open position to guide pick_for.
        p_knob_open = p_hinge + np.r_[0, 0, dist_knob_to_hinge]
        dest_open = place_at(p_knob_open[:2], z=p_knob_open[2])
        
        held_lid, why = pick_for(r, lid, dest_open)
        if held_lid is None:
            # Try a simpler grasp if the guided one fails
            held_lid, why = pick_for(r, lid, place_at(lid.center))
            if held_lid is None: return s.fail(why)
        
        # Calculate TCP offset
        offset = r.tcp() - p_knob_shut
        
        # Move the lid in an arc: shut -> open
        # Lift slightly first
        r.move_line(p_knob_shut + np.r_[0, 0, 0.02] + offset, topdown_R(0), T=1.0)
        
        # Simple 3-point arc to open the lid
        for theta in [np.pi/4, np.pi/2]:
            p_arc = p_hinge + dist_knob_to_hinge * np.r_[-u * np.cos(theta), 0, np.sin(theta)]
            # Correction: the unit vector u is from base to knob. 
            # The vector from hinge to knob (shut) is -u.
            # P(theta) = P_hinge + R * cos(theta) * (-u) + R * sin(theta) * [0,0,1]
            p_arc = p_hinge + dist_knob_to_hinge * (np.r_[-u * np.cos(theta), np.sin(theta)]) # This is wrong
            # Correcting vector logic:
            p_arc = p_hinge + dist_knob_to_hinge * np.r_[-u[0]*np.cos(theta), -u[1]*np.cos(theta), np.sin(theta)]
            r.move_line(p_arc + offset, topdown_R(0), T=1.0)
            
        let_go(r, held_lid)

    # 3. Put the cube into the chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # The open chest is likely a 'tray'.
        chest = sc.find('tray')
        if chest is None:
            # Fallback: the largest block that isn't the cube.
            all_blocks = sc.all('block')
            cube_now = sc.find('block', near=cube.center)
            if cube_now is None: return s.fail('perception')
            chest = sc.find('block', exclude=[cube_now])
        
        if chest is None:
            return s.fail('perception')
            
        cube_now = sc.find('block', near=cube.center)
        if cube_now is None: return s.fail('perception')
        
        # The cube goes inside. Use a conservative floor height.
        if chest.kind == 'tray':
            dest_cube = place_in(chest, cube_now, floor=0.004)
        else:
            dest_cube = place_at(chest.center, z=0.004)
        
        held_cube, why = pick_for(r, cube_now, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # The open lid is now a 'block'. Find it near the hinge.
        lid_now = sc.find('block', near=p_hinge)
        if lid_now is None:
            return s.fail('perception')
        
        # Find the knob on the open lid
        knobs = protrusions(lid_now)
        p_knob_now = knobs[0].xyz if knobs else lid_now.center
        
        # Grasp for closing: target is the shut position.
        dest_shut = place_at(p_knob_shut[:2], z=p_knob_shut[2])
        held_lid_close, why = pick_for(r, lid_now, dest_shut)
        if held_lid_close is None:
            return s.fail(why)
        
        offset = r.tcp() - p_knob_now
        
        # Move the lid in an arc: open -> shut
        for theta in [np.pi/4, 0]:
            p_arc = p_hinge + dist_knob_to_hinge * np.r_[-u[0]*np.cos(theta), -u[1]*np.cos(theta), np.sin(theta)]
            r.move_line(p_arc + offset, topdown_R(0), T=1.0)
            
        let_go(r, held_lid_close)

    return None

