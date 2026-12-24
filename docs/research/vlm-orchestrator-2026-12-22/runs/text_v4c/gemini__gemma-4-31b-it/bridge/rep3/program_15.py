from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    1. Identify two pillars (standing wooden blocks) and one plank (long flat block).
    2. Position the two pillars upright on the table at a distance D=8cm.
    3. Lay the plank across the tops of the pillars.

    Engineering Choices:
    - Perception: The plank is the longest part in the scene. The pillars are the next two longest.
      The library may classify them as 'block', 'tray', or 'lid', so we rely on 
      the length attribute to distinguish them.
    - Geometry:
        - Center C = [0.15, 0.0] (positioned for good reachability).
        - Pillar targets: t1 = [0.15, -0.04], t2 = [0.15, 0.04].
        - Bridge axis: Y-axis (az = pi/2).
        - Distance D = 0.08m. Since pillars are ~3cm wide, the clear gap is ~5cm (> 4cm).
        - Plank length (12-14cm) comfortably spans the 11cm footprint (D + width).
    - Stability:
        - Use 'compliant=True' and slow 'descent_speed' for all placements.
        - Use a conservative hover height (z + 0.05m) to avoid collisions.
        - Use 'at=mid' for picking pillars and the plank to ensure a stable grasp.
    - Performance:
        - Minimize r.home() and see(r) calls to avoid TimeoutError.
        - Use initial perception for pillar movements and a single re-scan for the plank.
    """

    # 1. Initial Perception
    with step(r, 'perception') as s:
        r.home()
        sc = see(r)
        all_parts = sc.all()
        if len(all_parts) < 3:
            return s.fail('perception')
        
        # Identify parts based on length.
        sorted_parts = sorted(all_parts, key=lambda p: p.length if p.length is not None else 0, reverse=True)
        plank_init = sorted_parts[0]
        pillars_init = sorted_parts[1:3]
        if len(pillars_init) < 2:
            return s.fail('perception')
        p1_init, p2_init = pillars_init[0], pillars_init[1]
        
        # Determine target bridge height from seen pillars, fallback to 4cm.
        h_pillar = (p1_init.top + p2_init.top) / 2 if (p1_init.top and p2_init.top) else 0.04

    # 2. Geometry Planning
    C = [0.15, 0.0]
    D = 0.08
    t1 = [C[0], C[1] - D/2]
    t2 = [C[0], C[1] + D/2]
    az_plank = math.pi / 2

    # 3. Position Pillars
    pillar_targets = [(p1_init, t1), (p2_init, t2)]
    for i, (p_start, target) in enumerate(pillar_targets):
        with step(r, f'move_pillar_{i}') as s_move:
            # Use a place_at for a simple table-top position.
            dest = place_at(target, z=0, hover=0.04, descent_speed=0.01)
            
            # Grab the pillar at mid-height for better stability during movement.
            held, why = pick_for(r, p_start, dest, at='mid')
            if held is None:
                return s_move.fail(why)
            
            # Place compliantly to ensure it stands upright on the table.
            res = put(r, held, dest, compliant=True, wait=0.2)
            if res:
                return s_move.fail(res)

    # 4. Place the Plank
    with step(r, 'place_plank') as s_plank:
        # Re-scan to get the current position of the plank after moving pillars.
        r.home()
        sc_final = see(r)
        all_parts_final = sc_final.all()
        if not all_parts_final:
            return s_plank.fail('perception')
        
        # Identify the plank as the longest part that is not at one of the pillar targets.
        plank_final = None
        max_len = -1
        for p in all_parts_final:
            dist_t1 = math.dist(p.center, t1)
            dist_t2 = math.dist(p.center, t2)
            if dist_t1 > 0.05 and dist_t2 > 0.05:
                if (p.length or 0) > max_len:
                    max_len = p.length or 0
                    plank_final = p
        
        if plank_final is None:
            # Fallback: just take the longest remaining part.
            plank_final = max(all_parts_final, key=lambda p: p.length if p.length is not None else 0)
        
        # The plank's underside reference point goes to the top of the pillars.
        dest_plank = place_at(
            C, 
            z=h_pillar, 
            orient=('axis', az_plank), 
            hover=h_pillar + 0.05, 
            descent_speed=0.01
        )
        
        # Grab the plank at mid-height.
        held, why = pick_for(r, plank_final, dest_plank, at='mid')
        if held is None:
            return s_plank.fail(why)
        
        # Place the plank slowly and compliantly across the pillars.
        res = put(r, held, dest_plank, compliant=True, wait=0.2)
        if res:
            return s_plank.fail(res)

    return None
