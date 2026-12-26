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
        
        lid_id = lid.id
        
        # Geometry setup
        # Chest front faces the base. Hinge is at the back top edge.
        # lid.normal is the xy unit vector across the long side (the depth axis).
        # The vector from base to chest center is roughly the direction of the chest.
        u_back = lid.normal if lid.normal @ lid.center > 0 else -lid.normal
        
        # Knob position is given by the library
        p_knob_xy = lid.knob.center
        # Hinge is at the back edge of the lid
        p_hinge_xy = lid.center + (lid.width / 2) * u_back
        
        # Radius of the knob's rotation
        R = np.linalg.norm(p_hinge_xy - p_knob_xy)
        u_arc = (p_hinge_xy - p_knob_xy) / R
        z_hinge = lid.top
        
        def get_arc_pos(theta_deg):
            theta = np.radians(theta_deg)
            # Projection on table moves from knob center towards hinge
            xy = p_hinge_xy - R * np.cos(theta) * u_arc
            # Height increases as it swings up
            z = z_hinge + R * np.sin(theta)
            return np.r_[xy, z]

        p_shut = get_arc_pos(0)
        p_open = get_arc_pos(100) # 100 degrees is well past vertical

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Use pick_for with the final goal (p_open) to ensure the grasp is reachable throughout
        # the motion. This helps avoid 'unreachable' during the arc.
        dest_open = place_at(p_open[:2], z=p_open[2], hover=p_open[2] + 0.05)
        held_lid, why = pick_for(r, lid, dest_open, at='top')
        if held_lid is None:
            return s.fail(why)
        
        # Move in a smooth arc
        for deg in [30, 60, 100]:
            target = get_arc_pos(deg)
            # We use move_line to intermediate points to approximate the arc.
            # Since we picked for the final pose, these should be reachable.
            r.move_line(target, R=None, T=1.0)
        
        # Release and clear
        let_go(r, held_lid)
        r.home()
        s.note(lid_opened=True)

    # --- Phase 3: Place the Cube ---
    with step(r, 'place_cube') as s:
        # Look again to find the chest and the cube
        sc = see(r)
        chest = sc.find('tray')
        # Exclude the lid (which may be seen as a block now)
        cube = sc.find('block', exclude=[p for p in sc.parts if p.id == lid_id])
        
        if cube is None:
            return s.fail('perception')
        
        if chest is not None:
            # The internal floor is ~4mm
            dest = place_in(chest, cube, floor=0.004)
        else:
            # Fallback to a calculated center if tray not identified as a tray
            chest_center_xy = (p_shut[:2] + p_hinge_xy) / 2
            dest = place_at(chest_center_xy, z=0.004)
        
        # Pick and put the cube
        held_cube, why = pick_for(r, cube, dest, at='auto')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest)
        if why:
            return s.fail(why)

    # --- Phase 4: Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # The open lid might be 'lid' or 'block'
        lid_open = sc.find('lid', near=p_open[:2], within=0.15)
        if lid_open is None:
            lid_open = sc.find('block', near=p_open[:2], within=0.15)
            
        if lid_open is None:
            return s.fail('perception')
        
        # Use pick_for with the shut position as the goal to ensure reachability
        dest_shut = place_at(p_shut[:2], z=p_shut[2], hover=p_shut[2] + 0.05)
        held_lid_close, why = pick_for(r, lid_open, dest_shut, at='top')
        if held_lid_close is None:
            return s.fail(why)
        
        # Move back along the arc to shut the lid
        for deg in [60, 30, 0]:
            target = get_arc_pos(deg)
            r.move_line(target, R=None, T=1.0)
        
        let_go(r, held_lid_close)
        r.home()
        
    return None
