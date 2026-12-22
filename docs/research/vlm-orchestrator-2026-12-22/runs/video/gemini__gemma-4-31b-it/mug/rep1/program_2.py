from lib3 import *

def run(r, sk, **options):
    """
    Task: Pick up a mug and place it into a basket with the handle pointing in the +x direction.
    
    Basket specifications:
    - Center: x = 0.02, y = 0.185 (m)
    - Inside size: 12 x 12 cm
    - Floor thickness: 4 mm (z = 0.004)
    - Wall height: 3 cm
    
    Mug specifications:
    - Identified as 'cup'
    - Handle orientation goal: +x direction (azimuth 0.0)
    """
    
    # 1. Perception phase: Find the mug and the basket
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Find the mug. sc.find returns the part with the most points (largest).
        mug = sc.find('cup')
        if mug is None:
            return s.fail('perception')
            
        # Find the basket. It is identified as a 'tray' due to its low height and rectangular shape.
        basket = sc.find('tray')
        if basket is None:
            return s.fail('perception')
            
        s.note(mug_pos=mug.center, basket_pos=basket.center)

    # 2. Define the destination: inside the basket, handle pointing to +x
    # floor=0.004 is given in the task description.
    # orient=('handle', 0.0) ensures the mug's handle points in the +x direction.
    dest = place_in(basket, mug, floor=0.004, orient=('handle', 0.0))

    # 3. Pick phase: Grasp the mug
    with step(r, 'pick') as s:
        # pick_for searches for a grasp that is compatible with the target place's poses.
        held, why = pick_for(r, mug, dest)
        if held is None:
            return s.fail(why)
            
    # 4. Put phase: Place the mug into the basket
    with step(r, 'put') as s:
        # put handles the transport, orientation alignment, and descent.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # 5. Final verification: Check if the mug is seated in the basket
    with step(r, 'verify') as s:
        res = check_in(r, 'cup', dest)
        if not res['ok']:
            s.note(check_in_failed=True)
        else:
            s.note(check_in_ok=True)

    return None
