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
            # Try both the record and the direct attributes found in traces
            if (hasattr(p, 'rod') and p.rod is not None) or hasattr(p, 'end_a'):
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

        # Determine bottle geometry from rod or custom attributes
        if hasattr(bottle, 'rod') and bottle.rod is not None:
            foot_xy = np.array(bottle.rod.a)
            neck_xy = np.array(bottle.rod.b)
            u_axis = np.array(bottle.rod.u)
            width = bottle.rod.radius * 2
            length = bottle.rod.length
        elif hasattr(bottle, 'end_a'):
            foot_xy = np.array(bottle.end_a)
            neck_xy = np.array(bottle.end_b)
            u_axis = (neck_xy - foot_xy) / np.linalg.norm(neck_xy - foot_xy)
            width = bottle.rod_r * 2 if hasattr(bottle, 'rod_r') else bottle.width
            length = np.linalg.norm(neck_xy - foot_xy)
        else:
            u_axis = bottle.axis if hasattr(bottle, 'axis') and bottle.axis is not None else radial(bottle.center)
            length = bottle.length if hasattr(bottle, 'length') else 0.075
            foot_xy = bottle.center - u_axis * (length / 2)
            neck_xy = bottle.center + u_axis * (length / 2)
            width = bottle.width

        # Grasp the bottle body, roughly 1/3 from the foot
        p_grasp_xy = foot_xy + 0.33 * (neck_xy - foot_xy)
        # Jaws square to the bottle's axis
        phi_u = np.arctan2(u_axis[1], u_axis[0])
        az_grasp = phi_u + np.pi/2
        
        # Reference point for placement is the foot
        ref_point = np.r_[foot_xy, 0]
        
        # Plan custom grasp
        plan = plan_grasp(r, p_grasp_xy, width, bottle.top, z=0.02, floor=0.0, 
                          ref=ref_point, az=[az_grasp, az_grasp + np.pi])
        
        if not plan.ok:
            return s.fail('unreachable')
            
        held_bottle, why = pick(r, lambda attempt: plan, retries=1)
        if held_bottle is None:
            return s.fail(why)

        # To use reorient (pitch), the bottle MUST be radial relative to the arm.
        # 1. Move to a "safe zone" where the bottle is aligned radially and high enough.
        v_rad = radial(bottle.center)
        safe_xy = 0.18 * v_rad
        safe_z = 0.15
        
        # Move TCP to align bottle axis with the radial direction
        # Using topdown_R(az_grasp) ensures the bottle axis is along v_rad
        r.move_line(np.r_[safe_xy, safe_z], R=topdown_R(az_grasp), T=1.5)

        # 2. Determine pitch direction to make it neck-up.
        # u_axis is the bottle axis (foot to neck). v_rad is radial vector.
        dot = np.dot(u_axis, v_rad)
        # If neck is further from base (dot > 0), pitch +pi/2 turns it vertical.
        # If neck is closer to base (dot < 0), pitch -pi/2 turns it vertical.
        angle = np.pi / 2.0 if dot > 0 else -np.pi / 2.0
        
        # Use a higher pivot to ensure reachability during the arc
        res = reorient(r, held_bottle, angle=angle, pivot='grip', to=np.r_[safe_xy, safe_z])
        if res:
            # If the first angle failed, try the opposite as a safety fallback
            res = reorient(r, held_bottle, angle=-angle, pivot='grip', to=np.r_[safe_xy, safe_z])
            if res:
                return s.fail(res)

        # 3. Place the bottle upright on the coaster.
        # Reference point is the foot; place it on coaster top.
        dest_bottle = place_at(coaster.center, z=coaster.top, hover=coaster.top + 0.05)
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

