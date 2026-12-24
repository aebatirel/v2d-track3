from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    1. Identify two pillars (short blocks) and one plank (long block).
    2. Position the two pillars upright on the table at a distance that ensures a clear gap >= 4cm.
    3. Lay the plank across the tops of the pillars so it is level and resting on both.

    Engineering Choices:
    - Perception: The plank is the longest part. The pillars are the other two blocks.
      Crucially, the library may identify the plank as a 'tray' because it is long and flat.
      We search for the longest part regardless of its 'kind'.
    - Geometry:
        - Bridge center C = [0.20, 0.0]. This is well within the robot's sweet spot (12-25 cm).
        - Bridge orientation: Along the Y-axis (az = pi/2).
        - Pillar positions: [0.20, -0.04] and [0.20, 0.04].
        - Distance between pillars D = 0.08m.
        - Pillar width is ~3cm, so clear gap is ~5cm, satisfying the >= 4cm requirement.
        - Plank length is 12-14cm. With D=8cm, the plank overhangs by ~2.5cm on each side, ensuring stability.
    - Stability:
        - Use 'compliant=True' during 'put' to avoid knocking over the pillars.
        - Slow 'descent_speed' (0.01 m/s) for gentle placement.
        - Use 'at=mid' for robust grasps of the blocks.
    """

    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # The plank is the longest part, whether identified as 'block' or 'tray'.
        plank_init = max(all_parts, key=lambda p: p.length if p.length is not None else 0)
        # Pillars are the other two blocks.
        pillars_init = [p for p in all_parts if p != plank_init]
        if len(pillars_init) < 2:
            return s.fail('perception')
        
        p1_init, p2_init = pillars_init[0], pillars_init[1]
        # The height of the pillars is needed for the plank's placement.
        # They are identical, so we use p1's top.
        h_pillar = p1_init.top

    # 2. Geometry Planning
    C = [0.20, 0.0]
    D = 0.08
    t1 = [C[0], C[1] - D/2]
    t2 = [C[0], C[1] + D/2]
    az_plank = math.pi / 2

    # 3. Position Pillars
    # We move the pillars first to create the base.
    pillar_targets = [(p1_init, t1), (p2_init, t2)]
    for i, (p_start, target) in enumerate(pillar_targets):
        with step(r, f'move_pillar_{i}') as s_move:
            # Refresh view to get updated positions and avoid stale data.
            sc_curr = see(r)
            # Find the pillar nearest to where it was initially.
            target_p = sc_curr.find(near=p_start.center, within=0.08)
            if target_p is None:
                return s_move.fail('perception')
            
            # Place pillar upright on the table.
            dest = place_at(target, z=0, descent_speed=0.01)
            
            # Grab at mid-height for stability.
            held, why = pick_for(r, target_p, dest, at='mid')
            if held is None:
                return s_move.fail(why)
            
            # Put down compliantly to avoid toppling the pillar.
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
        
        # Again, the plank is the longest part.
        plank_final = max(all_parts_final, key=lambda p: p.length if p.length is not None else 0)
        
        # The plank's underside (reference point) goes to the height of the pillars.
        # Orient the long axis along the Y-axis.
        dest_plank = place_at(
            C, 
            z=h_pillar, 
            orient=('axis', az_plank), 
            hover=h_pillar + 0.05, 
            descent_speed=0.01
        )
        
        # Grab plank at mid-height.
        held, why = pick_for(r, plank_final, dest_plank, at='mid')
        if held is None:
            return s_plank.fail(why)
        
        # Place the plank slowly and compliantly to avoid knocking over the pillars.
        res = put(r, held, dest_plank, compliant=True)
        if res:
            return s_plank.fail(res)

    return None
