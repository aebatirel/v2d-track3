from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the hinged lid by its knob.
    2. Place the cube into the chest.
    3. Close the lid.
    """

    # --- Phase 1: Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')
        
        # Identify key points and vectors for the hinge arc
        p_knob_shut = lid.knob.center
        z_knob_shut = lid.knob.top
        z_plate = lid.knob.base_top  # The top of the lid's plate
        
        # The depth direction (from front to back)
        u_back = radial(p_knob_shut)
        
        # The lid's depth is generally stored in lid.width
        l_depth = lid.width
        # The knob is 1 cm from the front edge, so the radius of the arc is depth - 1cm
        l_dist = l_depth - 0.01
        
        # The hinge axis is at the back edge
        p_hinge = p_knob_shut + l_dist * u_back
        z_hinge = z_plate
        
        def get_arc_pos(theta_deg):
            """Returns the XYZ of the knob for a given lid angle (degrees)."""
            theta = np.radians(theta_deg)
            xy = p_hinge - l_dist * np.cos(theta) * u_back
            z = z_hinge + l_dist * np.sin(theta)
            return np.r_[xy, z]

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # We grasp the knob at its shut position.
        # Using a low hover to avoid reach issues.
        dest_knob_shut = place_at(p_knob_shut, z=z_knob_shut, hover=z_knob_shut + 0.05)
        held_lid, why = pick_for(r, lid, dest_knob_shut, at='top')
        if held_lid is None:
            return s.fail(why)
        
        # Move the lid in an arc to 90 degrees.
        # Using a few intermediate steps to ensure smooth IK and physical movement.
        for deg in [30, 60, 90]:
            target = get_arc_pos(deg)
            r.move_line(target, T=1.2)
        
        let_go(r, held_lid)
        r.home()
        s.note(lid_opened=True)

    # --- Phase 3: Place the Cube ---
    with step(r, 'place_cube') as s:
        # Look again to find the chest interior (now that the lid is open)
        sc = see(r)
        chest = sc.find('tray')
        
        # Find the cube, ensuring we don't mistake the open lid (now a block) for the cube.
        cube = sc.find('block', exclude=[p for p in sc.parts if p.id == lid.id])
        if cube is None:
            return s.fail('perception')
        
        if chest is not None:
            # Use the library helper to place the cube inside the tray.
            # Floor height for the chest interior is approximately 4mm.
            dest = place_in(chest, cube, floor=0.004)
        else:
            # Fallback if the chest isn't seen as a tray: place at the approximate center.
            chest_center_xy = p_knob_shut + (l_dist / 2) * u_back
            dest = place_at(chest_center_xy, z=0.004)
            
        held_cube, why = pick_for(r, cube, dest, at='auto')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest)
        if why:
            return s.fail(why)

    # --- Phase 4: Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Attempt to find the lid by its ID first.
        lid_open = sc.get(lid)
        if lid_open is None:
            # Fallback: the lid might be perceived as a 'block' when tilted open.
            p_open = get_arc_pos(90)
            lid_open = sc.find('block', near=p_open[:2], within=0.1)
            
        if lid_open is None:
            return s.fail('perception')
        
        # The current position of the knob when the lid is at 90 degrees.
        p_knob_open = get_arc_pos(90)
        dest_knob_open = place_at(p_knob_open[:2], z=p_knob_open[2], hover=p_knob_open[2] + 0.05)
        
        # Grasp the knob at the open position.
        held_lid_close, why = pick_for(r, lid_open, dest_knob_open, at='top')
        if held_lid_close is None:
            # Retry with a middle grasp if top is unreachable.
            held_lid_close, why = pick_for(r, lid_open, dest_knob_open, at='mid')
            
        if held_lid_close is None:
            return s.fail(why)
        
        # Move the lid back along the arc to the shut position (0 degrees).
        for deg in [60, 30, 0]:
            target = get_arc_pos(deg)
            r.move_line(target, T=1.2)
            
        let_go(r, held_lid_close)
        r.home()
        
    return None
