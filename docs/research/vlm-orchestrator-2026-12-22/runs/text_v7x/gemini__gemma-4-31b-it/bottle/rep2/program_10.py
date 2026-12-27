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
            if hasattr(p, 'rod') and p.rod is not None:
                bottle = p
                break
        
        if bottle is None and blocks:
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

        # Bottle properties from rod record
        if hasattr(bottle, 'rod') and bottle.rod is not None:
            # API_v7x: rod.a is foot, rod.b is neck, rod.u is unit xy from a to b
            foot_xy = np.array(bottle.rod.a)
            neck_xy = np.array(bottle.rod.b)
            u_axis = np.array(bottle.rod.u)
            width = bottle.rod.radius * 2
            length = bottle.rod.length
        else:
            # Fallback logic if rod is missing
            u_axis = bottle.axis if hasattr(bottle, 'axis') and bottle.axis is not None else radial(bottle.center)
            length = bottle.length if hasattr(bottle, 'length') else 0.075
            foot_xy = bottle.center - u_axis * (length / 2)
            neck_xy = bottle.center + u_axis * (length / 2)
            width = bottle.width

        # Grasp the bottle at 30% of length from the foot
        p_grasp_xy = foot_xy + 0.3 * (neck_xy - foot_xy)
        # Jaws must be square to the bottle's axis
        az_grasp = np.arctan2(u_axis[1], u_axis[0]) + np.pi/2
        
        # Reference point for placement is the foot (underside)
        ref_point = np.r_[foot_xy, 0]
        
        # Custom grasp plan
        plan = plan_grasp(r, p_grasp_xy, width, bottle.top, z=0.02, floor=0.0, 
                          ref=ref_point, az=[az_grasp, az_grasp + np.pi])
        
        if not plan.ok:
            return s.fail('unreachable')
            
        held_bottle, why = pick(r, lambda attempt: plan, retries=1)
        if held_bottle is None:
            return s.fail(why)

        # To make the bottle stand vertical via reorient (pitch), 
        # the bottle's axis must be aligned with the arm's radial direction.
        phi_u = np.arctan2(u_axis[1], u_axis[0])
        # Move TCP to a point on the line of the bottle's axis
        # Dist 20cm from base is typically safe and reachable
        align_xy = 0.20 * np.r_[np.cos(phi_u), np.sin(phi_u)]
        
        # Move to alignment position before pitching
        current_tcp = r.tcp()
        r.move_line(np.r_[align_xy, current_tcp[2]], T=1.0)

        # Now the bottle axis is radial. 
        # Determine if neck is pointing away from base or towards base.
        v_rad = radial(align_xy)
        dot = np.dot(u_axis, v_rad)
        
        # If dot > 0, neck is further from base. 
        # pitch pi/2 rotates the radial axis [1,0,0] to vertical [0,0,1].
        angle = np.pi / 2.0 if dot > 0 else -np.pi / 2.0
        
        res = reorient(r, held_bottle, angle=angle, pivot='grip')
        if res:
            # Try opposite angle if first failed (though logic above should be correct)
            res = reorient(r, held_bottle, angle=-angle, pivot='grip')
            if res:
                return s.fail(res)

        # Place the bottle upright on the coaster.
        # Ref point is the foot; place it at the coaster's top.
        dest_bottle = place_at(coaster.center, z=coaster.top, hover=coaster.top + 0.05)
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

