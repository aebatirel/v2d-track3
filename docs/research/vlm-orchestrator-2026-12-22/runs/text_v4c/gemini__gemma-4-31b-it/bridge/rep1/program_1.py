from lib4 import *

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    - Two pillars (blocks standing on end) must be placed such that the plank (long block)
      can rest on both with a clear gap of at least 4 cm.
    - Plank must be level and spanning both pillars.
    """
    
    # Target positions for the bridge
    # Reach is roughly 12-25 cm from base.
    # We'll place pillars at 14 cm and 22 cm on the X-axis (azimuth 0).
    # Distance D = 8 cm. Pillar width is ~3 cm. Gap = 8 - 3 = 5 cm (>= 4 cm).
    # Plank length is 12-14 cm. Span required = D + width = 8 + 3 = 11 cm. (12-14 cm > 11 cm).
    P1_XY = (0.14, 0.0)
    P2_XY = (0.22, 0.0)
    PLANK_XY = (0.18, 0.0)
    
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 3:
            return s.fail('perception')
        
        # The plank is the longest block. Pillars are the shorter, taller ones.
        # plank.length is the 2D footprint length; pillars' footprint is small (~3cm).
        sorted_blocks = sorted(blocks, key=lambda b: b.length, reverse=True)
        plank = sorted_blocks[0]
        pillars = sorted_blocks[1:]
        
        if len(pillars) < 2:
            return s.fail('perception')
        
        # Store pillar height for the plank placement later
        pillar_height = pillars[0].top

    # Move Pillar 1
    with step(r, 'move_pillar_1') as s:
        place1 = place_at(P1_XY, z=0.0)
        held1, why = pick_for(r, pillars[0], place1)
        if held1 is None:
            return s.fail(why)
        
        res = put(r, held1, place1)
        if res:
            return s.fail(res)

    # Move Pillar 2
    with step(r, 'move_pillar_2') as s:
        place2 = place_at(P2_XY, z=0.0)
        held2, why = pick_for(r, pillars[1], place2)
        if held2 is None:
            return s.fail(why)
        
        res = put(r, held2, place2)
        if res:
            return s.fail(res)

    # Place the Plank
    # We use the height measured from the first look.
    # orient=('axis', 0.0) aligns the plank's long axis along the X-axis.
    with step(r, 'place_plank') as s:
        # The plank's reference point is its underside. 
        # We place it at the pillar height.
        place_plank = place_at(PLANK_XY, z=pillar_height, orient=('axis', 0.0))
        
        held_p, why = pick_for(r, plank, place_plank)
        if held_p is None:
            return s.fail(why)
        
        res = put(r, held_p, place_plank)
        if res:
            return s.fail(res)

    return None

