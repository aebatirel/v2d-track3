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
        
        # The chest front faces the robot base. 
        # The hinge is at the back. The vector from the base to the chest 
        # center is the approximate depth direction (u_back).
        p_knob_xy = lid.knob.center
        u_back = radial(p_knob_xy)
        
        # The knob is 1 cm from the front edge.
        # lid.width is the depth (short side).
        dist_to_hinge = lid.width - 0.01
        p_hinge_xy = p_knob_xy + dist_to_hinge * u_back
        z_hinge = lid.top # Top of the chest walls/lid plate
        
        def get_arc_pos(theta_deg):
            theta = np.radians(theta_deg)
            # Rotation around the hinge axis
            xy = p_hinge_xy - dist_to_hinge * np.cos(theta) * u_back
            z = z_hinge + dist_to_hinge * np.sin(theta)
            return np.r_[xy, z]

        p_shut = np.r_[p_knob_xy, lid.knob.top]
        p_open = get_arc_pos(60) # 60 degrees is enough to clear the cube

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # We use a simple Place at the current knob position.
        # This ensures the grasp is reachable at the start.
        # We avoid high hover to prevent pick_for from failing due to reach.
        dest_knob = place_at(p_knob_xy, z=lid.knob.top, hover=lid.knob.top + 0.05)
        held_lid, why = pick_for(r, lid, dest_knob, at='top')
        if held_lid is None:
            return s.fail(why)
        
        # Move in an arc. a few intermediate points to help the IK.
        for deg in [20, 40, 60]:
            target = get_arc_pos(deg)
            r.move_line(target, T=1.0)
        
        let_go(r, held_lid)
        r.home()
        s.note(lid_opened=True)

    # --- Phase 3: Place the Cube ---
    with step(r, 'place_cube') as s:
        sc = see(r)
        chest = sc.find('tray')
        # Exclude the lid if it's seen as a block
        cube = sc.find('block', exclude=[p for p in sc.parts if p.kind == 'lid'])
        
        if cube is None:
            return s.fail('perception')
        
        if chest is not None:
            # Chest internal floor is approx 4mm
            dest = place_in(chest, cube, floor=0.004)
        else:
            # Fallback center: middle between knob start and hinge
            chest_center_xy = (p_knob_xy + p_hinge_xy) / 2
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
        # Find the lid in its open state
        lid_open = sc.find('lid', near=p_open[:2], within=0.15)
        if lid_open is None:
            # It might be seen as a block when tilted
            lid_open = sc.find('block', near=p_open[:2], within=0.15)
            
        if lid_open is None:
            return s.fail('perception')
        
        # Grasp the knob at its current open position
        dest_knob_open = place_at(lid_open.center if lid_open.kind == 'block' else lid_open.knob.center, 
                                  z=lid_open.top, hover=lid_open.top + 0.05)
        held_lid_close, why = pick_for(r, lid_open, dest_knob_open, at='top')
        if held_lid_close is None:
            return s.fail(why)
        
        # Move back along the arc to shut
        for deg in [40, 20, 0]:
            target = get_arc_pos(deg)
            r.move_line(target, T=1.0)
        
        let_go(r, held_lid_close)
        r.home()
        
    return None

