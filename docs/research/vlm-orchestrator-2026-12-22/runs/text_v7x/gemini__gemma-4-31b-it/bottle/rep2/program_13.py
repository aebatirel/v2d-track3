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
        
        # The bottle is identified as the other block (rod-like).
        blocks = sc.all('block', exclude=[cube])
        bottle = None
        if blocks:
            # The bottle is identified as the block with rod attributes.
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
        # Refresh scene for current positions
        sc = see(r)
        coaster = sc.get(coaster)
        bottle = sc.get(bottle)
        if coaster is None or bottle is None:
            return s.fail('perception')

        # Identifying bottle geometry.
        # In this simulation, the 'block' with rod features has 'end_a' (foot) and 'end_b' (neck).
        if hasattr(bottle, 'end_a') and hasattr(bottle, 'end_b'):
            foot_xy = np.array(bottle.end_a)
            neck_xy = np.array(bottle.end_b)
        else:
            # Fallback geometry calculation
            u_axis = bottle.axis if hasattr(bottle, 'axis') and bottle.axis is not None else radial(bottle.center)
            length = bottle.length if hasattr(bottle, 'length') else 0.075
            foot_xy = bottle.center - u_axis * (length / 2)
            neck_xy = bottle.center + u_axis * (length / 2)

        L = np.linalg.norm(foot_xy - neck_xy)
        u_bottle = (foot_xy - neck_xy) / L # Vector from neck to foot
        
        # Grasp parameters: pick the body, not the neck.
        p_grasp_xy = neck_xy + 0.4 * L * u_bottle
        phi_bottle = np.arctan2(u_bottle[1], u_bottle[0])
        az_grasp = phi_bottle + np.pi/2
        
        # Reference point for the bottle is its foot.
        ref_point = np.r_[foot_xy, 0]
        
        # Custom grasp that defines the reference point at the foot.
        plan = plan_grasp(r, p_grasp_xy, bottle.width, bottle.top, z=0.02, floor=0.0, 
                          ref=ref_point, az=[az_grasp, az_grasp + np.pi])
        
        if not plan.ok:
            return s.fail('unreachable')
            
        held_bottle, why = pick(r, lambda attempt: plan, retries=1)
        if held_bottle is None:
            return s.fail(why)

        # Strategy to stand it up:
        # 1. Align the bottle so the foot is at the coaster and the neck points TOWARDS the base.
        # 2. Use reorient with the foot as pivot to pitch the neck up.
        # This ensures the neck remains in a reachable zone as it moves from horizontal to vertical.
        
        phi_coaster = np.arctan2(coaster.center[1], coaster.center[0])
        p_foot_target = np.r_[coaster.center, coaster.top + 0.02]
        
        # In a top-down grasp, the bottle's axis is along the hand's v-axis.
        # To align the v-axis with phi_coaster, the u-axis (turn) must be phi_coaster + pi/2.
        turn = phi_coaster + np.pi/2
        p_tcp, R_tcp = held_bottle.tcp_for(p_foot_target, turn)
        
        res_move = r.move_line(p_tcp, R_tcp, T=1.5)
        if not res_move[0]:
            r.log('move_refused', detail=res_move[1])

        # Pitch the bottle upright. 
        # Since the neck points towards the base, a positive angle (pitch towards base)
        # will lift the neck vertically.
        angle = np.pi / 2.0
        res_reorient = reorient(r, held_bottle, angle=angle, pivot=p_foot_target, to=p_foot_target)
        
        if res_reorient:
            # Try opposite angle if the bottle was grasped upside down
            res_reorient = reorient(r, held_bottle, angle=-angle, pivot=p_foot_target, to=p_foot_target)
            if res_reorient:
                return s.fail(res_reorient)

        # Final placement: lower the foot onto the coaster.
        dest_bottle = place_at(coaster.center, z=coaster.top, hover=coaster.top + 0.05)
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

