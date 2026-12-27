from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle upright on the coaster, neck up.
    1. Remove the cube from the coaster.
    2. Pick the bottle lying on its side.
    3. Orient the bottle so its axis is radial (pointing away from the base).
    4. Pivot the bottle to a vertical position using reorient.
    5. Place the bottle's foot on the coaster.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
            
        # Cube is a block on the coaster. Bottle is the other block (rod).
        cube = sc.find('block', near=coaster.center, within=0.06)
        bottle = sc.find('block', exclude=cube)
        
        if cube is None or bottle is None:
            return s.fail('perception')
        
        # The bottle should have 'rod' attributes.
        if bottle.rod is None:
            if cube.rod is not None:
                bottle, cube = cube, bottle
            else:
                return s.fail('perception')
        
        # Identify neck direction: rod.b is the thinner end (neck).
        # u_bottle is unit vector from foot (a) to neck (b).
        u_bottle = (bottle.rod.b - bottle.rod.a) / bottle.length
        phi_bottle = np.arctan2(u_bottle[1], u_bottle[0])
        phi_bottle_xy = u_bottle

    # Phase 2: Remove the cube from the coaster
    with step(r, 'clear_cube') as s:
        dest_cube = place_aside(r, cube)
        if dest_cube is None:
            return s.fail('unreachable')
        
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # Phase 3: Pick the bottle
    with step(r, 'pick_bottle') as s:
        # Pick the bottle at its center.
        # Use a generic place_at to avoid complex IK during pick_for.
        pick_target = place_at(bottle.center, z=0.0)
        held_bottle, why = pick_for(r, bottle, pick_target)
        if held_bottle is None:
            return s.fail(why)

    # Phase 4: Verticalize the bottle
    with step(r, 'verticalize') as s:
        # To use reorient to make the bottle vertical, the bottle axis must be radial.
        # Phi is the angle of the bottle's current position relative to the base.
        phi = np.arctan2(bottle.center[1], bottle.center[0])
        u_radial = np.r_[np.cos(phi), np.sin(phi)]
        
        # We want the bottle's neck to point in the u_radial direction.
        # The hand's azimuth (turn) determines the jaw closing direction.
        # Since pick_for picks across the short side, the bottle's long axis
        # is perpendicular to the jaws.
        # If turn = phi - pi/2, the jaws are at phi - pi/2, and the axis is at phi.
        target_turn = phi - np.pi / 2
        
        # Move to a safe reorientation point.
        # Previous attempts failed at z=0.07, trying a bit higher and closer.
        # 14 cm from base is usually a sweet spot for the SO-101 wrist range.
        to_xy = 0.14 * u_radial
        to_p = np.r_[to_xy, 0.12]
        
        # Move the held part to the reorientation pose.
        tcp_p, tcp_R = held_bottle.tcp_for(to_p, target_turn)
        ok, off = r.move_line(tcp_p, tcp_R, T=1.5)
        if not ok:
            s.note(move_line_failed=True)

        # Pitch the wrist 90 degrees.
        # With neck pointing away from base (radial) and a positive pitch of pi/2,
        # the neck moves up and the foot moves down.
        res = reorient(r, held_bottle, angle=np.pi / 2, pivot='grip', to=to_p)
        if res:
            return s.fail(res)

    # Phase 5: Place the vertical bottle on the coaster
    with step(r, 'put_on_coaster') as s:
        # The bottle is now vertical. The reference point is the underside (foot).
        dest_bottle = place_at(coaster.center, z=coaster.top)
        dest_bottle.descent_speed = 0.01  # slow and steady to avoid tipping
        
        # Put the bottle down.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

