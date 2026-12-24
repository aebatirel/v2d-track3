from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    1. Identify two pillars (standing blocks) and one plank (long block).
    2. Position the two pillars upright on the table at a distance D=8cm.
    3. Lay the plank across the tops of the pillars.

    Engineering Choices:
    - Perception: The plank is the longest part in the scene. The other two are pillars.
      Regardless of the 'kind' (block, tray, lid), we rely on length for identification.
    - Geometry:
        - Bridge Center C = [0.18, 0.0].
        - Pillar positions: P1 = [0.18, -0.04], P2 = [0.18, 0.04].
        - Bridge axis: Y-axis (az = pi/2).
        - Distance D = 0.08m ensures a clear gap of approx 5cm (8cm - 3cm pillar width), 
          which is > 4cm. Plank length (12-14cm) easily spans this.
    - Reachability: 
        - Use a more conservative C = [0.18, 0.0] to avoid workspace edges.
        - Use a lower hover height (z + 0.04) to reduce 'later_unreachable' errors.
    - Stability:
        - Use 'compliant=True' and slow 'descent_speed' for all placements to avoid
          tipping existing pillars.
    """

    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # The plank is the longest part.
        plank_init = max(all_parts, key=lambda p: p.length if p.length is not None else 0)
        # Pillars are the other two parts.
        others = [p for p in all_parts if p != plank_init]
        if len(others) < 2:
            return s.fail('perception')
        
        # Use the two largest remaining as pillars.
        pillars_init = sorted(others, key=lambda p: p.length if p.length is not None else 0, reverse=True)[:2]
        p1_init, p2_init = pillars_init[0], pillars_init[1]
        
        # Pillar height (approx 3.5-4.5 cm).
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
            # Re-see to get current positions and ensure the robot is folded.
            r.home()
            sc_curr = see(r)
            # Find the pillar closest to the original starting point.
            target_p = sc_curr.find(near=p_start.center, within=0.1)
            if target_p is None:
                return s_move.fail('perception')
            
            # Place pillar upright on the table.
            # Lower hover to 4cm above the table to improve reachability.
            dest = place_at(target, z=0, hover=0.04, descent_speed=0.01)
            
            # Grab at mid-height.
            held, why = pick_for(r, target_p, dest, at='mid')
            if held is None:
                return s_move.fail(why)
            
            # Put down compliantly to ensure it stands.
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
        
        # Identify plank as the longest part again.
        plank_final = max(all_parts_final, key=lambda p: p.length if p.length is not None else 0)
        
        # The plank's underside goes to the height of the pillars.
        # Orient along the Y axis to span the pillars.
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
        
        # Place the plank slowly and compliantly over the pillars.
        res = put(r, held, dest_plank, compliant=True)
        if res:
            return s_plank.fail(res)

    return None
