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
        
        # The bottle is the other block.
        blocks = sc.all('block', exclude=[cube])
        bottle = None
        if blocks:
            # The bottle is identified as the longer block with rod characteristics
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
        # Refresh scene to get accurate current positions
        sc = see(r)
        coaster = sc.get(coaster)
        bottle = sc.get(bottle)
        if coaster is None or bottle is None:
            return s.fail('perception')

        # Identify bottle geometry.
        # Based on the task, the bottle is a rod-like block.
        # We check which end is the foot (the wider end).
        if hasattr(bottle, 'end_a') and hasattr(bottle, 'end_b'):
            p_a = np.array(bottle.end_a)
            p_b = np.array(bottle.end_b)
            # Usually end_a is the foot, but let's be sure.
            # rod_r is body radius, narrow_r is neck radius.
            width_a = bottle.rod_r * 2 if hasattr(bottle, 'rod_r') else bottle.width
            width_b = bottle.narrow_r * 2 if hasattr(bottle, 'narrow_r') else bottle.width * 0.6
            
            if width_a >= width_b:
                foot_xy, neck_xy = p_a, p_b
            else:
                foot_xy, neck_xy = p_b, p_a
        else:
            # Fallback if end_a/b are missing
            u_axis = bottle.axis if hasattr(bottle, 'axis') and bottle.axis is not None else radial(bottle.center)
            length = bottle.length if hasattr(bottle, 'length') else 0.075
            foot_xy = bottle.center - u_axis * (length / 2)
            neck_xy = bottle.center + u_axis * (length / 2)

        # Grasp parameters
        L = np.linalg.norm(neck_xy - foot_xy)
        u_axis = (neck_xy - foot_xy) / L
        p_grasp_xy = foot_xy + 0.3 * L * u_axis # Grasp the body, not the neck
        
        # Jaws square to the bottle's axis
        phi_u = np.arctan2(u_axis[1], u_axis[0])
        az_grasp = phi_u + np.pi/2
        
        # Reference point for placement is the foot
        ref_point = np.r_[foot_xy, 0]
        
        # Plan custom grasp for the bottle
        # z=0.02 is typically the mid-height of a 3cm bottle
        plan = plan_grasp(r, p_grasp_xy, bottle.width, bottle.top, z=0.02, floor=0.0, 
                          ref=ref_point, az=[az_grasp, az_grasp + np.pi])
        
        if not plan.ok:
            return s.fail('unreachable')
            
        held_bottle, why = pick(r, lambda attempt: plan, retries=1)
        if held_bottle is None:
            return s.fail(why)

        # To stand the bottle up, we must align it radially to the base.
        # Then a wrist pitch will move the neck from horizontal to vertical.
        
        # 1. Align the bottle axis with the radial vector.
        phi = np.arctan2(u_axis[1], u_axis[0])
        p_align_xy = 0.20 * np.r_[np.cos(phi), np.sin(phi)]
        z_align = 0.10 # Lowered from 0.15 to ensure reachability
        R_align = topdown_R(phi + np.pi/2)
        
        # Move to alignment pose.
        # We use a slightly slower move for stability.
        res_move = r.move_line(np.r_[p_align_xy, z_align], R=R_align, T=1.5)
        if not res_move[0]:
            # If alignment failed, try to proceed anyway or fail
            r.log('alignment_refused', detail=res_move[1])

        # 2. Stand it up.
        # Since the bottle axis is radial and the neck points away from the base (at phi),
        # a positive angle (pitching wrist down) moves the neck UP towards the base.
        # Angle pi/2 makes the axis vertical.
        angle = np.pi / 2.0
        
        # Pivot at 'grip' to rotate around the hand's TCP.
        res_reorient = reorient(r, held_bottle, angle=angle, pivot='grip', to=np.r_[p_align_xy, z_align])
        if res_reorient:
            # Fallback to the opposite angle in case axis was inverted.
            res_reorient = reorient(r, held_bottle, angle=-angle, pivot='grip', to=np.r_[p_align_xy, z_align])
            if res_reorient:
                return s.fail(res_reorient)

        # 3. Place the bottle upright on the coaster.
        # Use place_at since the reference point (foot) is defined.
        dest_bottle = place_at(coaster.center, z=coaster.top, hover=coaster.top + 0.05)
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

