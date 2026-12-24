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
        # Consider both 'block' and 'lid' as the plank or pillars might be misidentified.
        candidates = sc.all('block') + sc.all('lid')
        if len(candidates) < 3:
            return s.fail('perception')
        
        # The two tallest are the pillars, the shortest is the plank.
        sorted_candidates = sorted(candidates, key=lambda b: b.top, reverse=True)
        pillars = sorted_candidates[:2]
        plank = sorted_candidates[-1]
        
        # Use the average height of the pillars for the plank's z-position.
        pillar_height = (pillars[0].top + pillars[1].top) / 2.0
        s.note(pillar_height=pillar_height)

    # Target layout:
    # Center-to-center distance D = 0.09m.
    # Pillar width W ~ 0.03m.
    # Gap = D - W ~ 0.06m (6cm >= 4cm).
    # Outer span = D + W ~ 0.12m (<= plank length 12-14cm).
    # Use x=0.20 to keep the bridge away from the robot's base for better reachability.
    p1_xy = (0.20, -0.045)
    p2_xy = (0.20, 0.045)
    plank_xy = (0.20, 0.0)
    plank_az = math.pi / 2  # Align the plank's long axis with the Y-axis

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
        # We use the 'plank' Part object from the first look.
        # pick_for will automatically look for this part's identity.
        # Reference point (underside) goes to the pillar height.
        dest_plank = place_at(plank_xy, z=pillar_height, orient=('axis', plank_az))
        
        # Slower descent speed to avoid knocking over the pillars.
        dest_plank.descent_speed = 0.01 
        
        held_plank, why = pick_for(r, plank, dest_plank)
        if held_plank is None:
            # If identity tracking failed, try one last look to find the shortest remaining part.
            sc_final = see(r)
            final_candidates = sc_final.all('block') + sc_final.all('lid')
            # Exclude targets where pillars were placed.
            plank_final = None
            for c in final_candidates:
                if math.hypot(c.center[0]-p1_xy[0], c.center[1]-p1_xy[1]) > 0.05 and \
                   math.hypot(c.center[0]-p2_xy[0], c.center[1]-p2_xy[1]) > 0.05:
                    if plank_final is None or c.top < plank_final.top:
                        plank_final = c
            
            if plank_final is None:
                return s.fail('perception')
            
            held_plank, why = pick_for(r, plank_final, dest_plank)
            if held_plank is None:
                return s.fail(why)
        
        why = put(r, held_plank, dest_plank)
        if why:
            return s.fail(why)

    return None
