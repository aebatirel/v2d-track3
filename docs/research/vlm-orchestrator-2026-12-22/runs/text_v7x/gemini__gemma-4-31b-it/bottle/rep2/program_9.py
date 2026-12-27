from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Stand the lying bottle upright on the coaster, neck up.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
            
        # The cube is a block sitting on the coaster.
        cube = sc.find('block', near=coaster)
        
        # The bottle is a block, likely with a 'rod' record.
        bottle = None
        blocks = sc.all('block', exclude=[cube])
        for p in blocks:
            # A bottle is identified by its rod record or length.
            if hasattr(p, 'rod') and p.rod is not None:
                bottle = p
                break
        
        if bottle is None and blocks:
            # Fallback to the longest block.
            bottle = max(blocks, key=lambda p: p.length if hasattr(p, 'length') else 0)
        
        if cube is None or bottle is None:
            return s.fail('perception')

    # Phase 2: Clear the cube from the coaster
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

    # Phase 3: Stand the bottle on the coaster
    with step(r, 'stand_bottle') as s:
        # Refresh scene to get current positions
        sc = see(r)
        coaster = sc.get(coaster)
        bottle = sc.get(bottle)
        if coaster is None or bottle is None:
            return s.fail('perception')

        # Handle the bottle using rod properties.
        if hasattr(bottle, 'rod') and bottle.rod is not None:
            end_a = np.array(bottle.rod.end_a) # Foot
            end_b = np.array(bottle.rod.end_b) # Neck
            width = bottle.rod.rod_r * 2
        else:
            # Fallback for blocks without rod record.
            u = bottle.axis if hasattr(bottle, 'axis') and bottle.axis is not None else radial(bottle.center)
            end_a = bottle.center - u * (bottle.length / 2)
            end_b = bottle.center + u * (bottle.length / 2)
            width = bottle.width

        L = np.linalg.norm(end_b - end_a)
        u_axis = (end_b - end_a) / L
        
        # To avoid 'unreachable' at the coaster (which is far), 
        # we grasp the bottle closer to the foot (end_a).
        # Grasp point at 30% from the foot.
        p_grasp_xy = end_a + 0.3 * (end_b - end_a)
        
        # Define a custom grasp using plan_grasp to ensure it's reachable 
        # and compatible with the standing target pose.
        target_p = np.r_[coaster.center, 0.3 * L]
        target_R = topdown_R(0)
        
        def check_reach(plan):
            # Basic check: can the arm reach the hand pose when the bottle is standing?
            q, off, turned = r.ik(target_p, target_R, plan.q_at)
            return off < 0.015, 50 * off
        
        phi = np.arctan2(p_grasp_xy[1], p_grasp_xy[0])
        az_to_try = [phi + np.pi/2, phi - np.pi/2]
        
        # Grasp from above, using end_a as the reference point for placement.
        plan = plan_grasp(r, p_grasp_xy, width, bottle.top, z=0.3 * L, floor=0.0, 
                          ref=end_a, az=az_to_try, check=check_reach)
        
        if not plan.ok:
            return s.fail('unreachable')
            
        held_bottle, why = pick(r, lambda attempt: plan, retries=1)
        if held_bottle is None:
            return s.fail(why)

        # To safely reorient, we move the bottle slightly closer to the robot base.
        # This gives the wrist more room to pitch without hitting joint limits.
        current_tcp = r.tcp()
        safe_xy = current_tcp[:2] * 0.8
        r.move_line(np.r_[safe_xy, current_tcp[2]], T=1.0)

        # Determine the tilt angle to make the neck (end_b) point up.
        # If the neck is further from the base, a positive pitch (wrist down) lifts it.
        v_radial = radial(bottle.center)
        dot = np.dot(u_axis, v_radial)
        angle = np.pi / 2.0 if dot >= 0 else -np.pi / 2.0
        
        res = reorient(r, held_bottle, angle=angle, pivot='grip')
        if res:
            # Try the opposite angle if the first failed.
            res = reorient(r, held_bottle, angle=-angle, pivot='grip')
            if res:
                return s.fail(res)

        # Place the bottle upright on the coaster.
        # Since our ref point is end_a (the foot), we place it at coaster.top.
        dest_bottle = place_at(coaster.center, z=coaster.top, hover=coaster.top + 0.05)
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

