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
        
        # Find the mug (cup).
        mug = sc.find('cup')
        if mug is None:
            return s.fail('perception')
            
        # Find the basket. The task says it's fixed at (0.02, 0.185).
        # According to API, the basket (low, long) will be classified as a 'tray'.
        basket = sc.find('tray', near=(0.02, 0.185))
        if basket is None:
            # Fallback to any tray if the specific coordinate match is slightly off
            basket = sc.find('tray')
            if basket is None:
                return s.fail('perception')
        
        s.note(mug=mug.center, basket=basket.center)

    # Step 2: Define the target place
    # place_in creates a Place in the container.
    # floor=0.004: The basket floor is 4mm thick.
    # orient=('handle', 0.0): The handle should point in the +x direction (azimuth 0).
    dest = place_in(basket, mug, floor=0.004, orient=('handle', 0.0))

    # Step 3: Pick the mug for the destination
    with step(r, 'pick') as s:
        # pick_for searches for a grasp (side, azimuth, height) that is reachable 
        # for the destination pose and doesn't collide with the handle.
        held, why = pick_for(r, mug, dest)
        if held is None:
            return s.fail(why)
        
    # Step 4: Put the mug into the basket
    with step(r, 'put') as s:
        # put moves the held part, rotates it to the target orientation, 
        # and lowers it into the Place.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Step 5: Final verification
    # check_in looks again to see if a cup is now inside the basket area.
    check_in(r, 'cup', dest)

    return None

