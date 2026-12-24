from lib5 import *
import math

def run(r, sk, **options):
    """
    Build a toy bridge from two pillars and a plank.
    - Identify pillars (the two tallest blocks) and the plank (the shortest block).
    - Position pillars upright at a distance that allows the plank to span them with a gap >= 4cm.
    - Place the plank across the top of both pillars.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        # Identify the three blocks: the two tallest are pillars, the shortest is the plank.
        # Consider 'lid' as a fallback for 'block' in case of misclassification.
        candidates = sc.all('block') + sc.all('lid')
        if len(candidates) < 3:
            return s.fail('perception')
        
        sorted_candidates = sorted(candidates, key=lambda b: b.top, reverse=True)
        pillars = sorted_candidates[:2]
        plank = sorted_candidates[-1]
        
        # Determine height for plank placement.
        pillar_height = (pillars[0].top + pillars[1].top) / 2.0
        s.note(pillar_height=pillar_height)

    # Target layout:
    # Center-to-center distance D = 0.07m.
    # Typical Pillar width W ~ 0.03m.
    # Gap = D - W ~ 0.04m (4cm).
    # Outer span = D + W ~ 0.10m (well within plank length 12-14cm).
    # Move the bridge slightly closer to the robot base (x=0.17 instead of 0.20) 
    # to improve reachability for the plank's carrying poses.
    p1_xy = (0.17, -0.035)
    p2_xy = (0.17, 0.035)
    plank_xy = (0.17, 0.0)
    plank_az = math.pi / 2  # Long axis along the Y-axis

    # Move Pillar 1
    with step(r, 'place_pillar_1') as s:
        dest1 = place_at(p1_xy, z=0.0)
        held1, why = pick_for(r, pillars[0], dest1)
        if held1 is None:
            return s.fail(why)
        why = put(r, held1, dest1)
        if why:
            return s.fail(why)

    # Move Pillar 2
    with step(r, 'place_pillar_2') as s:
        dest2 = place_at(p2_xy, z=0.0)
        held2, why = pick_for(r, pillars[1], dest2)
        if held2 is None:
            return s.fail(why)
        why = put(r, held2, dest2)
        if why:
            return s.fail(why)

    # Move Plank
    with step(r, 'place_plank') as s:
        # Redetermine the plank's position. Since pillars have been moved to the targets,
        # we must identify the plank by excluding the targets to avoid picking a pillar.
        sc_final = see(r)
        all_blocks = sc_final.all('block') + sc_final.all('lid')
        
        plank_final = None
        for b in all_blocks:
            # A part is the plank if it is not near either pillar target.
            if math.hypot(b.center[0]-p1_xy[0], b.center[1]-p1_xy[1]) > 0.05 and \
               math.hypot(b.center[0]-p2_xy[0], b.center[1]-p2_xy[1]) > 0.05:
                plank_final = b
                break
        
        if plank_final is None:
            # Fallback: shortest block that isn't at the pillar positions.
            valid_blocks = [b for b in all_blocks if math.hypot(b.center[0]-plank_xy[0], b.center[1]-plank_xy[1]) > 0.04]
            if not valid_blocks:
                return s.fail('perception')
            plank_final = min(valid_blocks, key=lambda b: b.top)

        # Reference point (underside) goes to the pillar height.
        dest_plank = place_at(plank_xy, z=pillar_height, orient=('axis', plank_az))
        
        # Slower descent speed to avoid knocking over the pillars.
        dest_plank.descent_speed = 0.01 
        
        held_plank, why = pick_for(r, plank_final, dest_plank)
        if held_plank is None:
            return s.fail(why)
        
        why = put(r, held_plank, dest_plank)
        if why:
            return s.fail(why)

    return None
