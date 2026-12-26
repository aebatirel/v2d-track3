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
        
        # The chest is rectangular, fixed to the table, front towards the arm.
        # Lid's length is across the chest, width is the depth (6-7cm).
        # u_back is the direction from the base axis towards the back of the chest.
        u_back = radial(lid.center)
        
        # Hinge is at the back top edge of the chest.
        # Lid center is the middle of the plate. Distance to back edge is width / 2.
        p_hinge = lid.center + (lid.width / 2) * u_back
        z_hinge = lid.knob.base_top # Height of the plate's top surface
        
        # Knob is 1cm from the front edge. 
        # Distance from front edge to center is width / 2.
        # Distance from knob to center is (width / 2) - 0.01.
        p_knob_shut = lid.center - (lid.width / 2 - 0.01) * u_back
        z_knob_shut = lid.knob.top
        
        # Distance from knob to hinge (radius of rotation).
        l_dist = np.linalg.norm(p_knob_shut - p_hinge)
        
        def get_arc_pos(theta_deg):
            """Returns the XYZ of the knob for a given lid angle (degrees)."""
            theta = np.radians(theta_deg)
            # The lid rotates around p_hinge. At 0 deg, knob is at p_knob_shut.
            xy = p_hinge - l_dist * np.cos(theta) * u_back
            z = z_hinge + l_dist * np.sin(theta)
            return np.r_[xy, z]

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Grasp the knob. Using a a place at the knob's shut position.
        dest_knob_shut = place_at(p_knob_shut, z=z_knob_shut, hover=z_knob_shut + 0.05)
        
        # Try to pick the lid. 'at=top' ensures we grab the knob.
        held_lid, why = pick_for(r, lid, dest_knob_shut, at='top')
        if held_lid is None:
            # Fallback to 'mid' if 'top' is unreachable.
            held_lid, why = pick_for(r, lid, dest_knob_shut, at='mid')
            if held_lid is None:
                return s.fail(why)
        
        # Open the lid to 110 degrees (past upright) to clear the opening.
        for deg in [45, 90, 110]:
            target = get_arc_pos(deg)
            r.move_line(target, T=1.2)
        
        let_go(r, held_lid)
        r.home()

    # --- Phase 3: Place the Cube ---
    with step(r, 'place_cube') as s:
        sc = see(r)
        chest = sc.find('tray')
        
        # Find the cube. It's the block that isn't the open lid.
        blocks = sc.all(kind='block')
        if not blocks:
            return s.fail('perception')
        
        # The cube is generally further from the hinge than the lid parts are.
        cube_part = None
        max_dist = -1
        for b in blocks:
            d = np.linalg.norm(b.center - p_hinge)
            if d > max_dist:
                max_dist = d
                cube_part = b
        
        if cube_part is None:
            return s.fail('perception')
        
        if chest is not None:
            # Try the helper for placing in a container.
            dest = place_in(chest, cube_part, floor=0.004)
        else:
            # Fallback: approximate center of chest.
            chest_center_xy = p_hinge - (l_dist / 2) * u_back
            dest = place_at(chest_center_xy, z=0.004)
            
        held_cube, why = pick_for(r, cube_part, dest, at='auto')
        if held_cube is None:
            # If 'occupied' occurs, the lid might be seen as blocking the way.
            # We try a slightly higher hover or just fail.
            return s.fail(why)
        
        why = put(r, held_cube, dest)
        if why:
            return s.fail(why)

    # --- Phase 4: Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # When open, the lid might be identified as a 'block'.
        # Look for the knob specifically near the 110-degree position.
        p_open = get_arc_pos(110)
        
        # Find the smallest block near the open knob position to avoid picking the whole plate.
        candidates = sc.all(kind='block')
        knob_part = None
        min_size = 100.0
        for b in candidates:
            d = np.linalg.norm(b.center - p_open[:2])
            if d < 0.06:
                size = b.length * b.width
                if size < min_size:
                    min_size = size
                    knob_part = b
        
        # If we found nothing, try the original lid ID.
        if knob_part is None:
            knob_part = sc.get(lid)
            
        if knob_part is None:
            return s.fail('perception')
        
        # Target the open knob position.
        dest_knob_open = place_at(p_open[:2], z=p_open[2], hover=p_open[2] + 0.05)
        
        held_lid_close, why = pick_for(r, knob_part, dest_knob_open, at='top')
        if held_lid_close is None:
            held_lid_close, why = pick_for(r, knob_part, dest_knob_open, at='mid')
            
        if held_lid_close is None:
            return s.fail(why)
        
        # Move the lid back along the arc to shut it.
        for deg in [90, 45, 0]:
            target = get_arc_pos(deg)
            r.move_line(target, T=1.2)
            
        let_go(r, held_lid_close)
        r.home()
        
    return None

