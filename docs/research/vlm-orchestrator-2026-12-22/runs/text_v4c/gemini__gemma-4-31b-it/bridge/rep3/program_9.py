from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    1. Identify two pillars (short blocks) and one plank (long block).
    2. Position the two pillars upright on the table at a distance that ensures a clear gap >= 4cm.
    3. Lay the plank across the tops of the pillars so it is level and resting on both.

    Engineering Choices:
    - Identification: The plank is the longest part; the pillars are the other two blocks.
    - Geometry: 
        - Bridge center C = [0.16, 0.0]. 
        - Bridge orientation: Along the Y-axis (az = pi/2).
        - Pillar positions: [0.16, -0.04] and [0.16, 0.04].
        - Center-to-center distance D = 0.08m. With pillar width ~3cm, clear gap is ~5cm, satisfying the >= 4cm requirement.
        - Reachability: x=0.16 is a well-reachable distance for the SO-101.
    - Stability: 
        - Use 'compliant=True' during 'put' to avoid knocking over the pillars.
        - Low 'descent_speed' (0.01 m/s) for gentle placement.
        - Grasp at 'mid' height for stability.
    """

    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # The plank is the longest part.
        plank_init = max(all_parts, key=lambda p: p.length if p.length is not None else 0)
        # Pillars are the others.
        pillars_init = [p for p in all_parts if p != plank_init]
        if len(pillars_init) < 2:
            return s.fail('perception')
        
        p1_init, p2_init = pillars_init[0], pillars_init[1]
        # Use the first pillar's top as the height reference for the bridge.
        h_pillar = p1_init.top

    # 2. Geometry Planning
    C = [0.16, 0.0]
    D = 0.08
    t1 = [C[0], C[1] - D/2]
    t2 = [C[0], C[1] + D/2]
    az_plank = math.pi / 2

    # 3. Position Pillars
    pillar_targets = [(p1_init, t1), (p2_init, t2)]
    for i, (p_start, target) in enumerate(pillar_targets):
        with step(r, f'move_pillar_{i}') as s_move:
            # Refresh view to ensure accurate current positions.
            sc_curr = see(r)
            # Find the part closest to where the pillar was initially.
            target_p = sc_curr.find(near=p_start.center, within=0.06)
            if target_p is None:
                return s_move.fail('perception')
            
            # Place pillar upright on the table.
            dest = place_at(target, z=0, descent_speed=0.01)
            
            # Grab at mid-height.
            held, why = pick_for(r, target_p, dest, at='mid')
            if held is None:
                return s_move.fail(why)
            
            # Put down compliantly to avoid toppling.
            res = put(r, held, dest, compliant=True)
            if res:
                return s_move.fail(res)

    # 4. Place the Plank
    with step(r, 'place_plank') as s_plank:
        sc_final = see(r)
        all_parts_final = sc_final.all()
        if not all_parts_final:
            return s_plank.fail('perception')
        
        # The plank is the longest part in the final scene.
        plank_final = max(all_parts_final, key=lambda p: p.length if p.length is not None else 0)
        
        # Place the plank's underside (reference point) at the height of the pillars.
        # align the plank long axis along the Y-axis (az_plank).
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
