from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    1. Identify two pillars (wooden blocks) and one plank (long flat block).
    2. Place the pillars at a fixed distance (D=8cm) to ensure a clear gap >= 4cm.
    3. Lay the plank across the tops of the pillars.

    Engineering Choices:
    - C = [0.20, 0.0]: Center of the bridge. Moved further from the base (20cm) to 
      increase the robot's wrist maneuverability and reduce 'unreachable' failures.
    - D = 0.08m: Center-to-center distance. Pillars are ~3cm wide, so gap is ~5cm, 
      satisfying the >= 4cm requirement.
    - Plank orientation: Long axis along Y (az = pi/2).
    - Grasp: 'mid' height for both pillars and plank to balance stability and clearance.
    - Compliance: Used 'compliant=True' during put to prevent toppling pillars.
    """

    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        if not sc.parts or len(sc.parts) < 3:
            return s.fail('perception')
        
        # Plank is the longest part; pillars are the others.
        plank = max(sc.parts, key=lambda p: p.length if p.length is not None else 0)
        pillars = [p for p in sc.parts if p != plank]
        if len(pillars) < 2:
            return s.fail('perception')
        
        p1, p2 = pillars[0], pillars[1]
        # Estimate pillar height from the seen parts.
        h_pillar = (p1.top + p2.top) / 2

    # 2. Geometry Planning
    # Bridge centered at [0.20, 0.0], spanning along the Y-axis.
    C = [0.20, 0.0]
    D = 0.08
    t1 = [C[0], C[1] - D/2]
    t2 = [C[0], C[1] + D/2]
    az_plank = math.pi / 2

    # 3. Position Pillars
    pillar_targets = [(p1, t1), (p2, t2)]
    for i, (p_start, target) in enumerate(pillar_targets):
        with step(r, f'move_pillar_{i}') as s_move:
            # Refresh view to ensure current positions
            sc_curr = see(r)
            target_p = sc_curr.find('block', near=p_start.center, within=0.05)
            if target_p is None:
                # If 'block' label fails, find the nearest part to the original pillar center
                target_p = sc_curr.find(near=p_start.center, within=0.05)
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
        all_parts = sc_final.all()
        if not all_parts:
            return s_plank.fail('perception')
        
        # Identify plank again.
        plank_final = max(all_parts, key=lambda p: p.length if p.length is not None else 0)
        
        # Place the plank's underside (ref point) at the height of the pillars.
        # orient=('axis', az_plank) aligns the plank long axis along Y.
        dest_plank = place_at(
            C, 
            z=h_pillar, 
            orient=('axis', az_plank), 
            hover=h_pillar + 0.06, 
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

