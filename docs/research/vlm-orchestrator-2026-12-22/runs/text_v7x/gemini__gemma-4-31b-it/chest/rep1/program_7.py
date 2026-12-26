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
        # Chest faces the robot base. Hinge is at the back top edge.
        # u_hinge is the unit vector from the knob (center) to the hinge.
        # The lid.normal is the axis of the depth. 
        # We choose the normal that points away from the base.
        u = lid.normal
        if u @ lid.center < 0:
            u = -u
        u_hinge = u
        
        # R is the distance from the knob to the hinge.
        # Chest depth is ~6cm, knob is 1cm from front. R is approx 5cm.
        # Lid.width is typically the depth for this part.
        R = lid.width - 0.01 
        p_hinge_xy = lid.center + R * u_hinge
        z_hinge = lid.knob.base_top
        
        # Arc function for the knob position
        def get_arc_pos(theta_deg):
            theta = np.radians(theta_deg)
            # x = hinge - R*cos(theta)*u_hinge
            # z = hinge_z + R*sin(theta)
            # At theta=0: x = hinge - R*u = lid.center, z = z_hinge
            xy = p_hinge_xy - R * np.cos(theta) * u_hinge
            z = z_hinge + R * np.sin(theta) + (lid.top - z_hinge)
            return np.r_[xy, z]

        p_shut = get_arc_pos(0)
        p_mid = get_arc_pos(60)
        p_open = get_arc_pos(100)

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Grasp the knob at the shut position
        # Knob is a ball; top-down grasp is ideal.
        grasp_place = place_at(p_shut[:2], z=p_shut[2], hover=p_shut[2] + 0.05)
        held_lid, why = pick_for(r, lid, grasp_place, at='top')
        if held_lid is None:
            return s.fail(why)
        
        # Move in an arc to avoid colliding with the chest's rim
        r.move_line(p_mid, R=None, T=1.2)
        r.move_line(p_open, R=None, T=1.2)
        
        let_go(r, held_lid)
        s.note(lid_opened=True)

    # --- Phase 3: Place the Cube ---
    with step(r, 'place_cube') as s:
        # Look again to find the chest as a tray and the cube's current position
        sc = see(r)
        chest = sc.find('tray')
        # The cube is a block. Exclude any other blocks that might be the open lid.
        cube = sc.find('block', exclude=[p for p in sc.parts if p.id == lid_id])
        
        if cube is None:
            return s.fail('perception')
        
        # Determine the placement inside the chest
        if chest is not None:
            # Use library helper; interior floor is ~4mm
            dest = place_in(chest, cube, floor=0.004)
        else:
            # Fallback to calculated center if tray not identified
            chest_center_xy = (lid.center + p_hinge_xy) / 2
            dest = place_at(chest_center_xy, z=0.004)
        
        # Grasp the cube for the placement
        held_cube, why = pick_for(r, cube, dest, at='auto')
        if held_cube is None:
            # Retry with 'mid' if 'auto' is unreachable
            held_cube, why = pick_for(r, cube, dest, at='mid')
            if held_cube is None:
                return s.fail(why)
        
        why = put(r, held_cube, dest)
        if why:
            return s.fail(why)

    # --- Phase 4: Close the Lid ---
    with step(r, 'close_lid') as s:
        # The lid is now open and might be seen as a 'block' or 'lid'
        sc = see(r)
        # Find the part closest to the expected open knob position
        lid_open = None
        min_dist = 0.1
        for p in sc.parts:
            # The open lid is likely a block or lid
            if p.kind in ('block', 'lid'):
                d = np.linalg.norm(p.center - p_open[:2])
                if d < min_dist:
                    min_dist = d
                    lid_open = p
        
        if lid_open is None:
            return s.fail('perception')
        
        # Grasp the knob at the open position
        close_grasp_place = place_at(p_open[:2], z=p_open[2], hover=p_open[2] + 0.05)
        held_lid, why = pick_for(r, lid_open, close_grasp_place, at='top')
        if held_lid is None:
            return s.fail(why)
        
        # Move back along the arc to shut the lid
        r.move_line(p_mid, R=None, T=1.2)
        r.move_line(p_shut, R=None, T=1.2)
        
        let_go(r, held_lid)
        
    return None
