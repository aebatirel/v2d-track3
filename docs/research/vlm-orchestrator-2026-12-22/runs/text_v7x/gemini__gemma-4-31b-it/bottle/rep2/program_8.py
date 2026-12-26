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
        
        # The bottle is identified as a block, often with a 'rod' record.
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

        # To stand the bottle on the coaster, we need its foot on the surface.
        # The library's reference point for a bottle held by the middle is the center.
        # Thus, we set the destination Z to coaster_top + half_length.
        L = bottle.length
        dest_bottle = place_at(coaster.center, z=coaster.top + L / 2.0, hover=coaster.top + 0.1)
        
        # Pick the bottle. pick_for plans a grasp suitable for the target location.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)

        # Determine the correct pitch angle to make the neck go up.
        # Bottle axis: u = unit vector from foot (a) to neck (b).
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
        
        # If neck points away from base (dot > 0), we need a specific tilt.
        # Based on SO-101 kinematics, a positive angle turns the part's 'top' towards base.
        # We try to find the orientation that puts the neck (end b) up.
        dot = np.dot(u, v)
        # Try an angle that typically lifts the end furthest from the base.
        angle = np.pi / 2.0 if dot >= 0 else -np.pi / 2.0
        
        # To avoid 'unreachable' during the 90-deg turn, move the TCP closer to the base.
        # A point ~15cm from the base is usually a safe zone for wrist rotations.
        current_tcp = r.tcp()
        to_pos = current_tcp * 0.7 
        
        # Reorient the bottle to vertical.
        res = reorient(r, held_bottle, angle=angle, pivot='grip', to=to_pos)
        if res:
            # If the first attempt failed, try the opposite angle.
            res = reorient(r, held_bottle, angle=-angle, pivot='grip', to=to_pos)
            if res:
                # If both fail, try reorienting at a slightly higher position.
                to_pos_high = to_pos + np.r_[0, 0, 0.05]
                res = reorient(r, held_bottle, angle=angle, pivot='grip', to=to_pos_high)
                if res:
                    return s.fail(res)

        # Now that the bottle is upright, place it on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

