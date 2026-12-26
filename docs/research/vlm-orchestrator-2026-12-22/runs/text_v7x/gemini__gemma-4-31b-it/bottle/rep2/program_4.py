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
        
        # The bottle is a block, often identified by a 'rod' record.
        bottle = None
        for p in sc.all('block', exclude=[cube]):
            if p.rod is not None or (hasattr(p, 'length') and p.length > 0.06):
                bottle = p
                break
        
        if bottle is None:
            blocks = sc.all('block', exclude=[cube])
            if blocks:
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
        # Refresh scene to update bottle and coaster positions
        sc = see(r)
        coaster = sc.get(coaster)
        bottle = sc.get(bottle)
        if coaster is None or bottle is None:
            return s.fail('perception')

        # Target geometry: we want the bottle's foot on the coaster's top.
        # The robot's reference point for a lying bottle is its underside (the bottom line).
        # When the bottle is stood up, that original reference point is now on the side.
        # The distance from that side line to the foot is half the bottle's length.
        bottle_len = bottle.length
        target_z = coaster.top + (bottle_len / 2.0)
        
        # Place the bottle's (lying) reference point at this height over the coaster's center.
        dest_bottle = place_at(coaster.center, z=target_z)
        
        # Pick the bottle. To stand it up via 'reorient', its long axis must be in the 
        # arm's vertical plane (radial). 'pick_for' with a place often optimizes for this.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)

        # Determine rotation angle for "neck up".
        # bottle.axis (if provided by rod record) usually points foot -> neck.
        u = np.r_[0, 0]
        if bottle.rod is not None:
            u = (np.array(bottle.rod.b) - np.array(bottle.rod.a))
            u = u / np.linalg.norm(u)
        elif hasattr(bottle, 'axis') and bottle.axis is not None:
            u = bottle.axis
        else:
            # Fallback: approximate axis from center and endpoints if available.
            u = radial(bottle.center) 
            
        v = radial(bottle.center)
        
        # reorient(angle) pitches the hand about the axis square to the arm's plane.
        # If the bottle is radial and the neck points away (dot > 0), 
        # a negative pitch (angle < 0) lifts the neck up.
        dot = np.dot(u, v)
        angle = -np.pi / 2.0 if dot > 0 else np.pi / 2.0
        
        # Perform the stand-up motion. We move to the target xy and height while pitching.
        res = reorient(r, held_bottle, angle=angle, to=np.r_[coaster.center, target_z], pivot='grip')
        if res:
            # If failed, try the opposite angle just in case axis detection was flipped.
            res = reorient(r, held_bottle, angle=-angle, to=np.r_[coaster.center, target_z], pivot='grip')
            if res:
                return s.fail(res)

        # Final place on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None


