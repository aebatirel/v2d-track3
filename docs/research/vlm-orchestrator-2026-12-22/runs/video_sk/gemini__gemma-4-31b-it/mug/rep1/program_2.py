from lib3 import *

def run(r, sk, **options):
    """
    Task: Pick up a mug and place it into a basket, handle pointing in the +x direction.
    
    The basket is fixed at (0.02, 0.185) with a 4mm floor.
    The mug handle must end up at azimuth 0.0 (+x).
    """
    
    # Step 1: Perception
    with step(r, 'perception') as s:
        # see(r) returns a Scene object with typed parts.
        sc = see(r)
        
        # The target mug is a 'cup' and must have a handle.
        # We search for all cups and prefer the one with a handle.
        cups = sc.all('cup')
        mug = None
        for c in cups:
            if c.handle is not None:
                mug = c
                break
        
        # Fallback to the largest cup if no handle is explicitly detected
        if mug is None:
            mug = sc.find('cup')
            
        if mug is None:
            return s.fail('perception')
            
        # The basket is described as a tray (low and long).
        # It is fixed at x = 0.02, y = 0.185.
        basket = sc.find('tray', near=(0.02, 0.185))
        if basket is None:
            # Fallback to any tray if the coordinate match is slightly off
            basket = sc.find('tray')
            if basket is None:
                return s.fail('perception')
        
        s.note(mug_center=mug.center, basket_center=basket.center)

    # Step 2: Define the target place
    # place_in creates a Place in the container.
    # floor=0.004: The basket floor is 4mm thick.
    # orient=('handle', 0.0): The handle should point in the +x direction (azimuth 0).
    dest = place_in(basket, mug, floor=0.004, orient=('handle', 0.0))

    # Step 3: Pick the mug for the destination
    with step(r, 'pick') as s:
        # pick_for plans a grasp that is compatible with the destination pose
        # and ensures the gripper does not collide with the handle.
        held, why = pick_for(r, mug, dest)
        if held is None:
            return s.fail(why)
        
    # Step 4: Put the mug into the basket
    with step(r, 'put') as s:
        # put carries the mug, rotates it to the target azimuth,
        # and lowers it into the basket.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Step 5: Final verification
    # Verify that a cup is now located within the basket.
    check_in(r, 'cup', dest)

    return None
