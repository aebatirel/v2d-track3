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
        
        # p0 is the initial position of the knob center
        p0 = np.r_[lid.knob.center, lid.knob.top]
        # u is the unit vector from the base to the knob; 
        # the chest's front faces the base, so the hinge is roughly in direction u.
        u = radial(p0[:2])
        s.note(p0=p0, u=u)

    # 2. Open the lid
    # The lid is hinged at the back. Distance from knob to hinge is approx 5 cm.
    # To open it to ~60 degrees:
    # The knob moves in an arc centered at the hinge.
    # Hinge is roughly at p0[:2] + 0.05 * u.
    # Open position: p_open = Hinge - 0.05 * cos(60) * u + 0.05 * sin(60) * z_axis.
    # p_open = (p0[:2] + 0.05*u) - 0.025*u + 0.043*z = p0[:2] + 0.025*u + 0.043*z.
    with step(r, 'open_lid') as s:
        p_open = np.r_[p0[:2] + 0.025 * u, p0[2] + 0.043]
        # Use a simple place_at. We keep the height modest to avoid unreachable errors.
        dest_open = place_at(p_open[:2], z=p_open[2])
        
        held_lid, why = pick_for(r, lid, dest_open)
        if held_lid is None:
            # If the calculated p_open is unreachable, try a slightly different one.
            s.note(reason="trying alternate p_open")
            p_open_alt = np.r_[p0[:2] + 0.01 * u, p0[2] + 0.03]
            dest_open_alt = place_at(p_open_alt[:2], z=p_open_alt[2])
            held_lid, why = pick_for(r, lid, dest_open_alt)
            if held_lid is None:
                return s.fail(why)
            dest_open = dest_open_alt

        why = put(r, held_lid, dest_open)
        if why:
            return s.fail(why)
        s.note(p_open=p_open)

    # 3. Put the cube into the chest
    with step(r, 'place_cube') as s:
        # Look again to find the open chest (which should now be a 'tray') and the cube.
        sc = see(r)
        tray = sc.find('tray')
        # If not a tray, it might still be a 'block' (the chest body).
        if tray is None:
            tray = sc.find('block', exclude=(cube if cube in sc.parts else None))
            
        cube_now = sc.find('block')
        
        if tray is None or cube_now is None:
            return s.fail('perception')
        
        # Use place_in for the chest. Walls and floor are 4mm thick.
        # We pass the tray part to place_in; it uses the inside center.
        try:
            dest_cube = place_in(tray, cube_now, floor=0.004)
        except ValueError:
            # Fallback if tray isn't recognized as a container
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
        lid_now = sc.find('lid')
        if lid_now is None:
            return s.fail('perception')
        
        # Bring the lid back to the shut position p0.
        dest_close = place_at(p0[:2], z=p0[2])
        
        held_lid, why = pick_for(r, lid_now, dest_close)
        if held_lid is None:
            # For the close move, which is near the base, we might need a simpler pick.
            # pick_for might be too strict.
            held_lid, why = pick(r, lid_now)
            if held_lid is None:
                return s.fail(why)
            # If using pick, we manually move to p0.
            r.move_line(p0, held_lid.plan.R, T=2.0)
            let_go(r, held_lid)
        else:
            # Use put for the standard flow.
            why = put(r, held_lid, dest_close)
            if why:
                return s.fail(why)

    return None

