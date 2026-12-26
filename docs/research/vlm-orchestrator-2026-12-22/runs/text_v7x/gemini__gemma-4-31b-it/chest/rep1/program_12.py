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
        
        # The lid is a flat plate with a knob.
        # The hinge is along the back top edge.
        # The distance from the knob to the hinge is approximately lid.width - 1cm.
        p_knob_shut = lid.knob.center
        z_knob_shut = lid.knob.top
        z_plate = lid.knob.base_top
        
        # The depth direction (from front to back). 
        # The chest's front faces the base, so radial(p_knob_shut) is a good approximation.
        u_back = radial(p_knob_shut)
        
        # Using lid.width as the depth dimension (chest is ~6cm deep, 8-9cm wide).
        l_depth = lid.width
        l_dist = l_depth - 0.01
        
        # The hinge axis is at the back edge.
        p_hinge = p_knob_shut + l_dist * u_back
        z_hinge = z_plate
        
        def get_arc_pos(theta_deg):
            """Returns the XYZ of the knob for a given lid angle (degrees)."""
            theta = np.radians(theta_deg)
            # x,y relative to hinge: -cos(theta)*dist along u_back, sin(theta)*dist along z
            xy = p_hinge - l_dist * np.cos(theta) * u_back
            z = z_hinge + l_dist * np.sin(theta)
            return np.r_[xy, z]

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Use 'at=mid' to allow more flexibility in the wrist pitch.
        # Lower hover to avoid overhead reach issues.
        dest_knob_shut = place_at(p_knob_shut, z=z_knob_shut, hover=z_knob_shut + 0.05)
        held_lid, why = pick_for(r, lid, dest_knob_shut, at='mid')
        if held_lid is None:
            # Retry with top if mid fails.
            held_lid, why = pick_for(r, lid, dest_knob_shut, at='top')
            if held_lid is None:
                return s.fail(why)
        
        # Open the lid to 110 degrees to ensure it's completely clear of the chest interior.
        # a 110-degree open means it leans back past upright.
        for deg in [45, 90, 110]:
            target = get_arc_pos(deg)
            r.move_line(target, T=1.2)
        
        let_go(r, held_lid)
        r.home()
        s.note(lid_opened=True)

    # --- Phase 3: Place the Cube ---
    with step(r, 'place_cube') as s:
        # Look again to find the chest interior and the cube.
        sc = see(r)
        chest = sc.find('tray')
        
        # Ensure we pick the cube, not the open lid (which may be seen as a block).
        # Find the block furthest from the hinge (the cube is usually further away).
        blocks = sc.all(kind='block')
        if not blocks:
            return s.fail('perception')
        
        # The cube is not the part that is "on" the chest or very near the hinge.
        cube = None
        best_dist = -1
        for b in blocks:
            d = np.linalg.norm(b.center - p_hinge)
            if d > best_dist:
                best_dist = d
                cube = b
                
        if cube is None:
            return s.fail('perception')
        
        if chest is not None:
            # Chest interior floor is ~4mm.
            dest = place_in(chest, cube, floor=0.004)
        else:
            # Fallback: place at the chest's approximate middle.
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
        # Use the original ID to find the lid.
        lid_open = sc.get(lid)
        if lid_open is None:
            # If ID is lost, find the block nearest to the open position.
            p_open = get_arc_pos(110)
            lid_open = sc.find('block', near=p_open[:2], within=0.1)
            
        if lid_open is None:
            return s.fail('perception')
        
        p_knob_open = get_arc_pos(110)
        # Specifically target the knob's position.
        dest_knob_open = place_at(p_knob_open[:2], z=p_knob_open[2], hover=p_knob_open[2] + 0.05)
        
        # Try to grasp the lid's knob.
        held_lid_close, why = pick_for(r, lid_open, dest_knob_open, at='mid')
        if held_lid_close is None:
            held_lid_close, why = pick_for(r, lid_open, dest_knob_open, at='top')
            
        if held_lid_close is None:
            return s.fail(why)
        
        # Move the lid back along the arc to the shut position (0 degrees).
        for deg in [90, 45, 0]:
            target = get_arc_pos(deg)
            r.move_line(target, T=1.2)
            
        let_go(r, held_lid_close)
        r.home()
        
    return None

