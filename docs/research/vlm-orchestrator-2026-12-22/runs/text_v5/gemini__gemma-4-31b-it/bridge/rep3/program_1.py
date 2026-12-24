from lib5 import *
import math

def run(r, sk, **options):
    """
    Build a toy bridge from two pillars and a plank.
    - Identify pillars (tall blocks) and plank (flat block).
    - Position pillars upright at a distance that allows the plank to span them with a gap >= 4cm.
    - Place the plank across the top of both pillars.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # Distinguish pillars from plank by height (pillars: 3.5-4.5cm, plank: 1.0-1.4cm)
        # The two tallest are the pillars, the shortest is the plank.
        sorted_blocks = sorted(blocks, key=lambda b: b.top, reverse=True)
        pillars = sorted_blocks[:2]
        plank = sorted_blocks[2]
        
        # Store the height of the pillars for the plank placement
        pillar_height = pillars[0].top
        s.note(pillar_height=pillar_height)

    # Target layout:
    # Pillars placed at (0.18, -0.0375) and (0.18, 0.0375).
    # Distance d = 0.075m. 
    # Pillar width w ~ 0.03m. 
    # Gap = d - w = 0.045m (which is >= 4cm).
    # Span needed = d + w = 0.105m (plank L is 12-14cm, so this fits).
    p1_xy = (0.18, -0.0375)
    p2_xy = (0.18, 0.0375)
    plank_xy = (0.18, 0.0)
    plank_az = math.pi / 2  # Align the plank's long axis with the y-axis (across pillars)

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
        # Use the measured pillar height to set the underside of the plank.
        dest_plank = place_at(plank_xy, z=pillar_height, orient=('axis', plank_az))
        
        # Refresh look to ensure plank is still seen correctly if it shifted during pillar moves
        sc_refresh = see(r)
        plank_now = sc_refresh.get(plank)
        if plank_now is None:
            # Try to find the plank by its properties if ID tracking failed
            plank_now = sc_refresh.find('block', exclude=(pillars[0], pillars[1]))
            if plank_now is None:
                return s.fail('perception')

        held_plank, why = pick_for(r, plank_now, dest_plank)
        if held_plank is None:
            return s.fail(why)
        
        # Descent speed set slightly slower to avoid toppling pillars
        dest_plank.descent_speed = 0.01 
        why = put(r, held_plank, dest_plank)
        if why:
            return s.fail(why)

    return None
