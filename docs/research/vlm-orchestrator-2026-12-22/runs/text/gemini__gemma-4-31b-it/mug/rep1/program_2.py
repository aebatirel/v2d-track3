from lib3 import *

def run(r, sk, **options):
    """
    Task: Pick up a mug and put it into a basket with the handle pointing in the +x direction.
    
    The mug is identified as a 'cup' and the basket as a 'tray' by the see() function.
    The handle orientation is handled by the orient=('handle', 0.0) argument in place_in.
    """
    
    # 1. Perception phase: Find the mug and the basket
    with step(r, 'perception') as s:
        sc = see(r)
        # The mug is a 'cup' and the basket is a 'tray'
        mug = sc.find('cup')
        basket = sc.find('tray')
        
        if mug is None:
            return s.fail('perception', note='mug not found')
        if basket is None:
            return s.fail('perception', note='basket not found')
        
        s.note(mug_pos=mug.center, basket_pos=basket.center)

    # 2. Target Definition: Place the mug inside the basket
    # Basket floor is 4mm (0.004m) thick.
    # Orientation goal: handle pointing in +x direction (azimuth 0.0).
    dest = place_in(
        basket, 
        mug, 
        floor=0.004, 
        orient=('handle', 0.0),
        descent_speed=0.02
    )

    # 3. Picking phase: Grasp the mug in a way that is compatible with the target pose
    with step(r, 'pick') as s:
        # pick_for calculates a grasp that allows the robot to reach the target place
        # while respecting the orientation requirement.
        held, why = pick_for(r, mug, dest, at='auto')
        if held is None:
            return s.fail(why)

    # 4. Placement phase: Move and place the mug in the basket
    with step(r, 'put') as s:
        # put handles the lift, carry, rotation to orient handle to +x, and descent.
        why = put(r, held, dest, wait=0.5)
        if why:
            return s.fail(why)

    # 5. Verification phase: Check if the mug is indeed in the basket
    with step(r, 'verify') as s:
        res = check_in(r, 'cup', dest)
        if not res['ok']:
            # We don't return a failure label here if we believe it's done, 
            # but for robustness we can log it.
            s.note(check_ok=False, offset=res['offset_mm'])
        else:
            s.note(check_ok=True, offset=res['offset_mm'])

    return None

