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
        
        # Determine hinge parameters
        # The chest front faces the base, so the hinge is on the side farthest from the base.
        u_base = radial(lid.center)
        # lid.axis is the long axis of the lid.
        hinge_dir = lid.axis if np.dot(lid.axis, u_base) > 0 else -lid.axis
        
        p_knob_shut = np.r_[lid.knob.center, lid.knob.top - lid.knob.radius]
        # Knob is 1cm from the front edge, lid.length is the whole plate length.
        # Hinge is at the back edge.
        dist_knob_to_hinge = lid.length - 0.01
        p_hinge = p_knob_shut + dist_knob_to_hinge * np.r_[hinge_dir, 0]
        
        s.note(p_knob_shut=p_knob_shut, p_hinge=p_hinge, hinge_dir=hinge_dir)

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # Grasp the knob. Use a simple place_at to avoid unreachable errors during planning.
        # We pick it at its current position.
        dest_pick = place_at(p_knob_shut[:2], z=p_knob_shut[2])
        held_lid, why = pick_for(r, lid, dest_pick)
        if held_lid is None:
            return s.fail(why)
        
        # TCP offset to knob center (the gripper might not be exactly at p_knob_shut)
        # Grabbed the lid, current TCP is the tool center.
        # We need to maintain the relative offset while moving.
        tcp_start = r.tcp()
        offset = tcp_start - p_knob_shut
        
        # Move in an arc from 0 to 100 degrees (approx 1.75 rad)
        # TCP(theta) = P_hinge + R * (-cos(theta)*hinge_dir, sin(theta)*z) + offset
        R = dist_knob_to_hinge
        for theta in [np.pi/6, np.pi/3, np.pi/2, 1.7]:
            p_arc = p_hinge + R * np.r_[-np.cos(theta) * hinge_dir, np.sin(theta) * np.array([0,0,1])]
            # Use a simple orientation for the wrist
            r.move_line(p_arc + offset, topdown_R(0), T=1.0)
            
        let_go(r, held_lid)

    # 3. Put the cube into the chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # The chest is the largest block that is not the cube.
        # Or it's a tray.
        chest = sc.find('tray')
        if chest is None:
            # Find a block that isn't the cube.
            blocks = sc.all('block')
            cube_now = sc.find('block', near=cube.center)
            if cube_now is None: return s.fail('perception')
            
            chest = None
            for b in blocks:
                if b.id != cube_now.id:
                    chest = b
                    break
            if chest is None: return s.fail('perception')
        
        cube_now = sc.find('block', near=cube.center)
        if cube_now is None: return s.fail('perception')
        
        # If it's a block, find the opening on top.
        if chest.kind == 'block':
            ops = openings(chest)
            if not ops: return s.fail('perception')
            opening = ops[0]
            dest_cube = place_in_opening(chest, opening, cube_now, depth=0.01)
        else: # tray
            dest_cube = place_in(chest, cube_now, floor=0.004)
        
        held_cube, why = pick_for(r, cube_now, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # The open lid is likely a 'block'.
        # Search for a block near the hinge.
        lid_now = sc.find('block', near=p_hinge)
        if lid_now is None:
            # fallback: the block that isn't the cube and isn't the chest (if chest is block)
            blocks = sc.all('block')
            for b in blocks:
                # The open lid is usually tall/long
                if b.length > 0.05:
                    lid_now = b
                    break
            if lid_now is None: return s.fail('perception')
        
        # Find the knob on the open lid
        knobs = protrusions(lid_now)
        if not knobs:
            # Fallback to the center of the part
            p_knob_now = np.r_[lid_now.center, lid_now.top]
        else:
            p_knob_now = knobs[0].xyz
            
        # Target for grasp: pick it where it is.
        dest_pick_close = place_at(p_knob_now[:2], z=p_knob_now[2])
        held_lid_close, why = pick_for(r, lid_now, dest_pick_close)
        if held_lid_close is None:
            return s.fail(why)
        
        # Current offset
        tcp_now = r.tcp()
        offset_close = tcp_now - p_knob_now
        
        # Move back along the arc to 0 degrees
        R = dist_knob_to_hinge
        for theta in [np.pi/2, np.pi/4, 0]:
            p_arc = p_hinge + R * np.r_[-np.cos(theta) * hinge_dir, np.sin(theta) * np.array([0,0,1])]
            r.move_line(p_arc + offset_close, topdown_R(0), T=1.0)
            
        let_go(r, held_lid_close)

    return None

