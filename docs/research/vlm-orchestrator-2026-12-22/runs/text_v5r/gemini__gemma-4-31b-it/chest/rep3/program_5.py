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
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
        
        # Initial knob position p0
        p0 = np.r_[lid.knob.center, lid.knob.top]
        # u is the unit vector from the base to the knob
        u = radial(p0[:2])
        s.note(p0=p0, u=u)

    # 2. Open the lid
    # The lid is hinged at the back. Distance from knob to hinge is approx 5.5 cm.
    # Opening to ~60 degrees moves the knob up and slightly away from the arm.
    # p_open = p0 + (L-1)(1-cos(60))u + (L-1)sin(60)Up
    # Delta_u approx 0.055 * 0.5 = 0.0275; Delta_z approx 0.055 * 0.866 = 0.0476.
    with step(r, 'open_lid') as s:
        p_open_xy = p0[:2] + 0.027 * u
        p_open_z = p0[2] + 0.047
        
        # Use a low hover to avoid 'later_unreachable' errors at high reach.
        dest_open = place_at(p_open_xy, z=p_open_z, hover=p_open_z + 0.01)
        
        held_lid, why = pick_for(r, lid, dest_open)
        if held_lid is None:
            # Fallback: try a slightly different target if unreachable
            p_open_z_alt = p0[2] + 0.03
            dest_open_alt = place_at(p_open_xy, z=p_open_z_alt, hover=p_open_z_alt + 0.01)
            held_lid, why = pick_for(r, lid, dest_open_alt)
            if held_lid is None:
                return s.fail(why)
            dest_open = dest_open_alt

        why = put(r, held_lid, dest_open)
        if why:
            return s.fail(why)

    # 3. Put the cube into the chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # The chest should now be seen as a 'tray' if the lid is open.
        tray = sc.find('tray')
        
        # Use the cube nearest to the original cube's position
        cube_now = sc.find('block', near=cube.center)
        
        if tray is None or cube_now is None:
            # If chest is not seen as a tray, it might be a block.
            tray = sc.find('block', exclude=(cube_now if cube_now else None))
            if tray is None or cube_now is None:
                return s.fail('perception')
        
        # Chest dimensions: walls/floor are 4mm thick.
        try:
            dest_cube = place_in(tray, cube_now, floor=0.004)
        except (ValueError, TypeError):
            # Fallback to simple place_at if place_in fails
            dest_cube = place_at(tray.center, z=0.005)
        
        held_cube, why = pick_for(r, cube_now, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Try to find the lid by identity first, then by kind.
        lid_now = sc.get(lid) if lid else None
        if lid_now is None:
            lid_now = sc.find('lid')
        
        if lid_now is None:
            # The lid might be seen as a block or disc when open.
            # Find the part nearest to where we left the lid.
            lid_now = sc.find('block', near=p_open_xy)
            
        if lid_now is None:
            return s.fail('perception')
        
        # Bring the lid back to the shut position (p0).
        # Again, use a low hover to ensure reachability.
        dest_close = place_at(p0[:2], z=p0[2], hover=p0[2] + 0.01)
        
        held_lid, why = pick_for(r, lid_now, dest_close)
        if held_lid is None:
            # If pick_for is too strict, we use the lower-level pick and move_line.
            held_lid = pick(r, lid_now)
            if held_lid is None:
                return s.fail('grasp_miss')
            # Move back to p0 and release.
            r.move_line(p0, held_lid.plan.R, T=2.0)
            let_go(r, held_lid)
        else:
            why = put(r, held_lid, dest_close)
            if why:
                return s.fail(why)

    return None

