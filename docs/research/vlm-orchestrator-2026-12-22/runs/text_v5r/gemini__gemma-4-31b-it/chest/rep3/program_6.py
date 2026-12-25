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
        
        # p0: the knob's position when the lid is shut
        p0 = np.r_[lid.knob.center, lid.knob.top]
        # u: unit vector from base to the knob
        u = radial(p0[:2])
        s.note(p0=p0, u=u)

    # 2. Open the lid
    # The lid is hinged at the back. We swing it up and back.
    # 45 degrees should be enough for the cube to fit.
    # Distance from knob to hinge approx 5.5 cm.
    # delta_z = L * sin(45), delta_x = L * (1 - cos(45))
    delta_z = 0.055 * 0.707 # ~0.039m
    delta_x = 0.055 * (1 - 0.707) # ~0.016m
    
    p_open_xy = p0[:2] + delta_x * u
    p_open_z = p0[2] + delta_z
    
    with step(r, 'open_lid') as s:
        # Use a very low hover to prevent 'later_unreachable' errors.
        # pick_for requires a Place to ensure the whole motion is reachable.
        dest_open = place_at(p_open_xy, z=p_open_z, hover=p_open_z + 0.01)
        
        held_lid, why = pick_for(r, lid, dest_open)
        if held_lid is None:
            # Fallback to a slightly lower opening if 45 deg is unreachable
            p_open_z_alt = p0[2] + 0.025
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
        # When open, the chest should be seen as a 'tray'.
        tray = sc.find('tray')
        # Ensure we get the original cube.
        cube_now = sc.find('block', near=cube.center)
        
        if tray is None or cube_now is None:
            # Fallback: the chest might be seen as a 'block' if it's small/deep.
            # find the part that is NOT the cube.
            tray = sc.find('block', exclude=(cube_now if cube_now else None))
            if tray is None or cube_now is None:
                return s.fail('perception')
        
        #Chest floor is 4mm thick.
        try:
            # try using helper first.
            dest_cube = place_in(tray, cube_now, floor=0.004)
        except (ValueError, TypeError):
            # fallback to simple center placement.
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
        # Find the lid (it might be a 'lid' or a 'block' when open).
        lid_now = sc.get(lid) if lid else None
        if lid_now is None:
            lid_now = sc.find('lid')
        if lid_now is None:
            lid_now = sc.find('block', near=p_open_xy)
            
        if lid_now is None:
            return s.fail('perception')
        
        # Bring the lid back to the original shut position p0.
        dest_close = place_at(p0[:2], z=p0[2], hover=p0[2] + 0.01)
        
        held_lid, why = pick_for(r, lid_now, dest_close)
        if held_lid is None:
            # If pick_for is too restrictive for the closing motion, use primitive pick.
            held_lid = pick(r, lid_now)
            if held_lid is None:
                return s.fail('grasp_miss')
            # Linear move back to shut position.
            r.move_line(p0, held_lid.plan.R, T=2.0)
            let_go(r, held_lid)
        else:
            why = put(r, held_lid, dest_close)
            if why:
                return s.fail(why)

    return None

