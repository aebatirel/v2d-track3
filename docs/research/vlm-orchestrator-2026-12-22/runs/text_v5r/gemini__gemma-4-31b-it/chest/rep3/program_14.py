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
        
        # lid.knob.center is the xy of the knob's center
        # lid.knob.top is the height of the ball's top
        # lid.knob.radius is the radius of the ball
        p_knob_shut = np.r_[lid.knob.center, lid.knob.top - lid.knob.radius]
        u = radial(lid.center) # unit vector from arm base to the knob
        
        # Chest dimensions: lid is ~6cm long, knob is 1cm from front edge.
        # The chest front faces the base, so the hinge is further from the base.
        # Vector from knob to hinge is roughly in direction u.
        dist_knob_to_hinge = lid.length - 0.01
        p_hinge = p_knob_shut + dist_knob_to_hinge * np.r_[u, 0]
        
        s.note(p_knob_shut=p_knob_shut, p_hinge=p_hinge)

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # The lid opens to ~110 degrees. We'll aim for 90 degrees (vertical)
        theta_open = np.pi / 2
        p_knob_open = p_hinge + dist_knob_to_hinge * np.r_[-u[0] * np.cos(theta_open), -u[1] * np.cos(theta_open), np.sin(theta_open)]
        
        # Target place to ensure pick_for chooses a grasp reachable during the arc
        dest_open = place_at(p_knob_open[:2], z=p_knob_open[2])
        
        held_lid, why = pick_for(r, lid, dest_open)
        if held_lid is None:
            # Fallback to a simpler grasp
            held_lid, why = pick_for(r, lid, place_at(lid.center))
            if held_lid is None: return s.fail(why)
        
        # Calibrate TCP offset to the knob center
        offset = r.tcp() - p_knob_shut
        
        # Move the lid in an arc from 0 to 90 degrees
        # We use a few points to define the arc
        for theta in [np.pi/6, np.pi/3, np.pi/2]:
            p_arc = p_hinge + dist_knob_to_hinge * np.r_[-u[0] * np.cos(theta), -u[1] * np.cos(theta), np.sin(theta)]
            r.move_line(p_arc + offset, topdown_R(0), T=1.0)
            
        let_go(r, held_lid)

    # 3. Put the cube into the chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Once the lid is open, the chest should be seen as a 'tray'
        chest = sc.find('tray')
        if chest is None:
            # Fallback: find a block that is not the cube
            all_blocks = sc.all('block')
            cube_now = sc.find('block', near=cube.center)
            if cube_now is None: return s.fail('perception')
            chest = sc.find('block', exclude=[cube_now])
            if chest is None: return s.fail('perception')
        
        cube_now = sc.find('block', near=cube.center)
        if cube_now is None: return s.fail('perception')
        
        # Chest floor is 4mm thick, inner height is ~3.6cm.
        if chest.kind == 'tray':
            dest_cube = place_in(chest, cube_now, floor=0.004)
        else:
            # If it's a block, use center and a safe z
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
        # The open lid is likely a 'block'. Find it near the hinge.
        lid_now = sc.find('block', near=p_hinge)
        if lid_now is None:
            return s.fail('perception')
        
        # Use protrusions to find the knob on the open lid
        knobs = protrusions(lid_now)
        p_knob_now = knobs[0].xyz if knobs else lid_now.center
        
        # Target for grasp: the shut position
        dest_shut = place_at(p_knob_shut[:2], z=p_knob_shut[2])
        held_lid_close, why = pick_for(r, lid_now, dest_shut)
        if held_lid_close is None:
            return s.fail(why)
        
        # Re-calculate TCP offset for the current grasp
        offset = r.tcp() - p_knob_now
        
        # Move the lid in an arc from 90 degrees back to 0
        for theta in [np.pi/3, np.pi/6, 0]:
            p_arc = p_hinge + dist_knob_to_hinge * np.r_[-u[0] * np.cos(theta), -u[1] * np.cos(theta), np.sin(theta)]
            r.move_line(p_arc + offset, topdown_R(0), T=1.0)
            
        let_go(r, held_lid_close)

    return None
