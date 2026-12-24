from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    1. Identify two pillars (short blocks) and one plank (long block).
    2. Position the two pillars upright on the table at a distance (D=8cm) to ensure a clear gap >= 4cm.
    3. Lay the plank across the tops of the pillars so it is level and resting on both.

    Engineering Choices:
    - Perception: The plank is identified as the longest part in the scene.
      The pillars are the other two block-like parts.
    - Geometry:
        - Bridge center C = [0.18, 0.0]. This is slightly closer to the base than 0.20 to 
          provide better reachability for the wrist roll during placement.
        - Bridge orientation: Along the Y-axis (az = pi/2).
        - Pillar positions: [0.18, -0.04] and [0.18, 0.04].
        - Distance between pillars D = 0.08m. Given pillars are ~3cm wide, 
          the clear gap is ~5cm, which satisfies the >= 4cm requirement.
        - Plank length is 12-14cm, so D=8cm provides a stable overhang of 2-3cm.
    - Stability & Reachability:
        - Increased 'hover' height to 15cm for the plank to prevent 'later_unreachable' 
          errors and avoid collisions.
        - Use 'compliant=True' and slow 'descent_speed' (0.01 m/s) to avoid knocking 
          over the pillars.
        - Use 'at=mid' for robust grasps.
    """

    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # The plank is the longest part, potentially identified as 'block' or 'tray'.
        plank_init = max(all_parts, key=lambda p: p.length if p.length is not None else 0)
        # Pillars are the other two blocks.
        pillars_init = [p for p in all_parts if p != plank_init]
        if len(pillars_init) < 2:
            return s.fail('perception')
        
        # Use the two largest of the remaining parts as pillars.
        pillars_init = sorted(pillars_init, key=lambda p: p.length if p.length is not None else 0, reverse=True)[:2]
        p1_init, p2_init = pillars_init[0], pillars_init[1]
        
        # Record the height of the pillars.
        h_pillar = p1_init.top

    # 2. Geometry Planning
    C = [0.18, 0.0]
    D = 0.08
    t1 = [C[0], C[1] - D/2]
    t2 = [C[0], C[1] + D/2]
    az_plank = math.pi / 2

    # 3. Position Pillars
    pillar_targets = [(p1_init, t1), (p2_init, t2)]
    for i, (p_start, target) in enumerate(pillar_targets):
        with step(r, f'move_pillar_{i}') as s_move:
            # Refresh view to avoid stale data and locate the pillar.
            sc_curr = see(r)
            target_p = sc_curr.find(near=p_start.center, within=0.1)
            if target_p is None:
                return s_move.fail('perception')
            
            # Place pillar upright on the table.
            # Using high hover (10cm) to ensure no clipping of existing parts.
            dest = place_at(target, z=0, hover=0.1, descent_speed=0.01)
            
            # Grab at mid-height.
            held, why = pick_for(r, target_p, dest, at='mid')
            if held is None:
                return s_move.fail(why)
            
            # Put down compliantly to ensure it stands upright without tipping.
            res = put(r, held, dest, compliant=True)
            if res:
                return s_move.fail(res)

    # 4. Place the Plank
    with step(r, 'place_plank') as s_plank:
        # Refresh view to find the plank.
        sc_final = see(r)
        all_parts_final = sc_final.all()
        if not all_parts_final:
            return s_plank.fail('perception')
        
        # The plank is the longest part.
        plank_final = max(all_parts_final, key=lambda p: p.length if p.length is not None else 0)
        
        # The plank's underside (reference point) goes to the height of the pillars.
        # We use a high hover (15cm) to resolve 'later_unreachable' issues.
        dest_plank = place_at(
            C, 
            z=h_pillar, 
            orient=('axis', az_plank), 
            hover=h_pillar + 0.15, 
            descent_speed=0.01
        )
        
        # Grab plank at mid-height.
        held, why = pick_for(r, plank_final, dest_plank, at='mid')
        if held is None:
            return s_plank.fail(why)
        
        # Place the plank slowly and compliantly to avoid toppling the pillars.
        res = put(r, held, dest_plank, compliant=True)
        if res:
            return s_plank.fail(res)

    return None

