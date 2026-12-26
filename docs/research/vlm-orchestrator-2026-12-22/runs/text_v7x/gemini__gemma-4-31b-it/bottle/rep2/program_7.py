from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Stand the lying bottle upright on the coaster, neck up.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
            
        # The cube is a block sitting on the coaster.
        cube = sc.find('block', near=coaster)
        
        # The bottle is a block, identified by a 'rod' record or its length.
        bottle = None
        blocks = sc.all('block', exclude=[cube])
        for p in blocks:
            if p.rod is not None or (hasattr(p, 'length') and p.length > 0.05):
                bottle = p
                break
        
        if bottle is None and blocks:
            bottle = max(blocks, key=lambda p: p.length if hasattr(p, 'length') else 0)
        
        if cube is None or bottle is None:
            return s.fail('perception')

    # Phase 2: Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        dest_cube = place_aside(r, cube)
        if dest_cube is None:
            return s.fail('unreachable')
        
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # Phase 3: Stand the bottle on the coaster
    with step(r, 'stand_bottle') as s:
        # Refresh scene to get updated positions
        sc = see(r)
        coaster = sc.get(coaster)
        bottle = sc.get(bottle)
        if coaster is None or bottle is None:
            return s.fail('perception')

        # Destination: center of the coaster's top.
        # For a standing bottle, the reference point (underside middle) is the center of the foot.
        dest_bottle = place_at(coaster.center, z=coaster.top, hover=coaster.top + 0.1)
        
        # Pick the bottle. pick_for finds a grasp suitable for the target location.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)

        # Determine the correct pitch angle to make the neck go up.
        # Bottle rod: a is foot, b is neck.
        u = np.r_[0, 0]
        if bottle.rod is not None:
            u = (np.array(bottle.rod.b) - np.array(bottle.rod.a))
            u = u / np.linalg.norm(u)
        elif hasattr(bottle, 'axis') and bottle.axis is not None:
            u = bottle.axis
        else:
            u = radial(bottle.center) 
            
        # Radial vector from base to bottle.
        v = radial(bottle.center)
        
        # For the SO-101, pitching the wrist 'down' (negative angle) typically 
        # lifts the part's end that is further from the base.
        # If the neck (u) is pointing away from the base (dot > 0),
        # then a negative angle should lift the neck.
        dot = np.dot(u, v)
        angle = -np.pi / 2.0 if dot >= 0 else np.pi / 2.0
        
        # CRITICAL: Reorient the bottle BEFORE moving it to the coaster.
        # Moving a long horizontal bottle to a far point often causes 'unreachable' 
        # because the TCP cannot be at the destination with a horizontal orientation.
        # We reorient it while it is still close to the pick location (nearer to base).
        
        # Lift slightly if not already (pick_for does a small lift, but we ensure safety).
        r.lift(0.02)
        
        # Use 'grip' as the pivot to keep the rotation localized to the hand.
        res = reorient(r, held_bottle, angle=angle, pivot='grip')
        if res:
            # If the calculated angle failed, try the opposite as a last resort.
            res = reorient(r, held_bottle, angle=-angle, pivot='grip')
            if res:
                return s.fail(res)

        # Now that the bottle is upright, it is much easier to move and place on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
