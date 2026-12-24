from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    1. Identify two pillars (standing wooden blocks) and one plank (long flat block).
    2. Position the two pillars upright on the table at a distance D=8cm.
    3. Lay the plank across the tops of the pillars.

    Engineering Choices:
    - Perception: The plank is the longest part in the scene. The pillars are shorter.
      The library may classify them as 'block', 'tray', or 'lid', so we rely on 
      the length attribute to distinguish them.
    - Geometry:
        - Center C = [0.16, 0.0] (moved slightly closer to the base to improve reachability).
        - Pillar targets: t1 = [0.16, -0.04], t2 = [0.16, 0.04].
        - Bridge axis: Y-axis (az = pi/2).
        - Distance D = 0.08m. Since pillars are ~3cm wide, the clear gap is ~5cm (> 4cm).
        - Plank length (12-14cm) comfortably spans the 11cm footprint (D + width).
    - Stability:
        - Use 'compliant=True' and slow 'descent_speed' for all placements.
        - Use a conservative hover height (z + 0.04m) to avoid collisions.
    - Robustness:
        - Use r.home() and see(r) before each major step.
        - Find parts using the nearest center to their previous known position.
    """

    # 1. Initial Perception
    with step(r, 'perception') as s:
        r.home()
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # Identify the plank as the longest part.
        plank_init = max(all_parts, key=lambda p: p.length if p.length is not None else 0)
        
        # Identify the two pillars as the other two largest parts.
        others = [p for p in all_parts if p != plank_init]
        if len(others) < 2:
            return s.fail('perception')
        
        pillars_init = sorted(others, key=lambda p: p.length if p.length is not None else 0, reverse=True)[:2]
        p1_init, p2_init = pillars_init[0], pillars_init[1]
        
        # Use the tallest pillar to determine the bridge height.
        h_pillar = max(p1_init.top if p1_init.top else 0, p2_init.top if p2_init.top else 0)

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
            r.home()
            sc_curr = see(r)
            # Find the pillar closest to the original starting position.
            target_p = sc_curr.find(near=p_start.center, within=0.1)
            if target_p is None:
                return s_move.fail('perception')
            
            # Place pillar upright on the table (z=0).
            dest = place_at(target, z=0, hover=0.04, descent_speed=0.01)
            
            # Grab at mid-height to avoid toppling.
            held, why = pick_for(r, target_p, dest, at='mid')
            if held is None:
                return s_move.fail(why)
            
            # Put down compliantly to ensure it stands upright.
            res = put(r, held, dest, compliant=True)
            if res:
                return s_move.fail(res)

    # 4. Place the Plank
    with step(r, 'place_plank') as s_plank:
        r.home()
        sc_final = see(r)
        all_parts_final = sc_final.all()
        if not all_parts_final:
            return s_plank.fail('perception')
        
        # Identify the plank as the longest part again.
        plank_final = max(all_parts_final, key=lambda p: p.length if p.length is not None else 0)
        
        # The plank's underside reference point goes to the top of the pillars.
        dest_plank = place_at(
            C, 
            z=h_pillar, 
            orient=('axis', az_plank), 
            hover=h_pillar + 0.04, 
            descent_speed=0.01
        )
        
        # Grab plank at mid-height.
        held, why = pick_for(r, plank_final, dest_plank, at='mid')
        if held is None:
            return s_plank.fail(why)
        
        # Place the plank slowly and compliantly across the pillars.
        res = put(r, held, dest_plank, compliant=True)
        if res:
            return s_plank.fail(res)

    return None

