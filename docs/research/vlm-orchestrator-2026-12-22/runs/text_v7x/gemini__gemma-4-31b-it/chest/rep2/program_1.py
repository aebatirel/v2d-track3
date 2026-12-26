from lib7x import *
import numpy as np

def run(r, sk, **options):
    # 1. Perceive the initial scene
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None:
            return s.fail('perception')
        if cube is None:
            # Cube might be hidden or misidentified, but it should be there.
            # We'll look for it again after opening the lid.
            pass

    # 2. Open the lid
    # The lid is hinged at the back. We need to grip the knob and swing it open.
    # L = distance from knob to hinge approx 5.5 cm
    L = 0.055
    p_knob = lid.center
    u_depth = p_knob / np.linalg.norm(p_knob)
    z_knob = lid.knob.top
    p_knob_3d = np.r_[p_knob, z_knob]
    
    # Arc formula: P(theta) = P_knob + L(1-cos(theta))*u_depth + L*sin(theta)*Z
    def lid_arc(theta):
        return p_knob_3d + L * (1 - np.cos(theta)) * np.r_[u_depth, 0] + L * np.sin(theta) * np.r_[0, 0, 1]

    with step(r, 'open_lid') as s:
        # Plan a grasp for the knob. The knob is a small ball, so we use a width of ~2cm.
        phi = np.arctan2(p_knob[1], p_knob[0])
        # Azimuths square to the depth direction
        az_options = [phi + np.pi/2, phi - np.pi/2]
        
        plan = plan_grasp(r, p_knob, 0.02, z_knob, z=z_knob, az=az_options, floor=z_knob - 0.02)
        if not plan.ok:
            return s.fail('unreachable')
            
        # Pick the knob without lifting it straight up, as it's hinged.
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Swing the lid open to ~110 degrees (1.9 radians)
        def open_motion(u):
            theta = 1.9 * u
            return lid_arc(theta), held.R()
            
        ok, worst = r.follow(lambda u: open_motion(u)[0], lambda u: open_motion(u)[1], T=4.0)
        if not ok:
            s.note(follow_failed=True)
            
        r.open(held.plan.gap_open)
        r.home()

    # 3. Put the cube into the chest
    with step(r, 'find_chest_and_cube') as s:
        sc = see(r)
        # The chest might be a tray or a block with an opening
        chest = sc.find('tray')
        if chest is None:
            chest = sc.find('block', exclude=[cube] if cube else [])
            if chest is None:
                return s.fail('perception')
        
        cube = sc.find('block', exclude=[chest])
        if cube is None:
            return s.fail('perception')

    with step(r, 'place_cube') as s:
        # Determine the destination
        if chest.kind == 'tray':
            dest = place_in(chest, cube, floor=0.004)
        else:
            # Find the opening in the block
            openings_list = openings(chest)
            if not openings_list:
                return s.fail('perception')
            opening = openings_list[0]
            dest = place_in_opening(chest, opening, cube)
            
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
            
        p_knob = lid.center
        # Re-calculate vectors in case the lid moved slightly
        u_depth = p_knob / np.linalg.norm(p_knob)
        z_knob = lid.knob.top
        p_knob_3d = np.r_[p_knob, z_knob]
        
        # The lid is now open, so we need to grip it at its current position.
        # Current position is roughly lid_arc(1.9)
        p_open = lid_arc(1.9)
        phi_open = np.arctan2(p_open[1], p_open[0])
        az_options = [phi_open + np.pi/2, phi_open - np.pi/2]
        
        # We grip the knob at its open position
        plan = plan_grasp(r, p_open[:2], 0.02, p_open[2], z=p_open[2], az=az_options, floor=p_open[2] - 0.02)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Swing the lid shut: theta from 1.9 back to 0
        def close_motion(u):
            theta = 1.9 * (1 - u)
            return lid_arc(theta), held.R()
            
        ok, worst = r.follow(lambda u: close_motion(u)[0], lambda u: close_motion(u)[1], T=4.0)
        
        r.open(held.plan.gap_open)
        r.home()

    return None

