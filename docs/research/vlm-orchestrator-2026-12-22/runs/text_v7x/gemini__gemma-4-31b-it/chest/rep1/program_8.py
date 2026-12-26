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
        
        # The chest front faces the base. Hinge is at the back top edge.
        # lid.normal is the xy unit vector across the long side (the depth axis).
        u_hinge = lid.normal
        if u_hinge @ lid.center < 0:
            u_hinge = -u_hinge
        
        # Lid dimensions: length is width of chest, width is depth of chest.
        # Knob is 1cm from front edge. Hinge is at the back. 
        # Lid overhangs front by 3mm.
        # R = depth - (knob_to_front) - (overhang)
        R = lid.width - 0.013 
        p_hinge_xy = lid.center + R * u_hinge
        z_hinge = lid.top - 0.004 # Hinge is at the top of the chest walls
        
        def get_arc_pos(theta_deg):
            theta = np.radians(theta_deg)
            # Projection on table moves from knob_center towards hinge
            xy = p_hinge_xy - R * np.cos(theta) * u_hinge
            # Height increases as it swings up
            # At theta=0, z = lid.top.
            z = z_hinge + R * np.sin(theta) + (lid.top - z_hinge)
            return np.r_[xy, z]

        p_shut = get_arc_pos(0)
        p_open = get_arc_pos(80) # 80 degrees is sufficient to clear the opening

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Grasp the knob at the shut position
        # We use a dummy place to get a good grasp for the knob
        grasp_place = place_at(p_shut[:2], z=p_shut[2], hover=p_shut[2] + 0.05)
        held_lid, why = pick_for(r, lid, grasp_place, at='top')
        if held_lid is None:
            return s.fail(why)
        
        # Move in an arc to avoid colliding with the chest's rim
        # Points on the arc: 0, 20, 40, 60, 80 degrees
        for deg in [20, 40, 60, 80]:
            target = get_arc_pos(deg)
            ok, off = r.move_line(target, R=None, T=1.0)
            if not ok:
                s.note(f"move_line failed at {deg} deg")
        
        let_go(r, held_lid)
        s.note(lid_opened=True)

    # --- Phase 3: Place the Cube ---
    with step(r, 'place_cube') as s:
        # Look again to find the chest as a tray and the cube
        sc = see(r)
        chest = sc.find('tray')
        # Find the cube, excluding the open lid (which may now be a block)
        cube = sc.find('block', exclude=[p for p in sc.parts if p.id == lid_id])
        
        if cube is None:
            return s.fail('perception')
        
        if chest is not None:
            # Use library helper; interior floor is ~4mm
            dest = place_in(chest, cube, floor=0.004)
        else:
            # Fallback to calculated center if tray not identified
            chest_center_xy = (p_shut[:2] + p_hinge_xy) / 2
            dest = place_at(chest_center_xy, z=0.004)
        
        held_cube, why = pick_for(r, cube, dest, at='auto')
        if held_cube is None:
            held_cube, why = pick_for(r, cube, dest, at='mid')
            if held_cube is None:
                return s.fail(why)
        
        why = put(r, held_cube, dest)
        if why:
            return s.fail(why)

    # --- Phase 4: Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # The open lid is likely a 'block' or 'lid' near the open position
        lid_open = sc.find('block', near=p_open[:2], within=0.1)
        if lid_open is None:
            lid_open = sc.find('lid', near=p_open[:2], within=0.1)
            
        if lid_open is None:
            return s.fail('perception')
        
        # Grasp the knob at the open position
        close_grasp_place = place_at(p_open[:2], z=p_open[2], hover=p_open[2] + 0.05)
        held_lid_close, why = pick_for(r, lid_open, close_grasp_place, at='top')
        if held_lid_close is None:
            return s.fail(why)
        
        # Move back along the arc to shut the lid
        for deg in [60, 40, 20, 0]:
            target = get_arc_pos(deg)
            ok, off = r.move_line(target, R=None, T=1.0)
            if not ok:
                s.note(f"move_line failed at {deg} deg")
        
        let_go(r, held_lid_close)
        
    return None
