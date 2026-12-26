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
        
        # The bottle is also a block, but it has a 'rod' record (lying on its side).
        bottle = None
        for p in sc.all('block', exclude=[cube]):
            if p.rod is not None:
                bottle = p
                break
        
        # Fallback: if rod record is missing, find the longest block.
        if bottle is None:
            blocks = sc.all('block', exclude=[cube])
            if blocks:
                bottle = max(blocks, key=lambda p: p.length)
        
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

        # The destination is the bottle standing upright on the coaster.
        # reference point: middle of the foot's underside.
        dest_bottle = place_on(coaster, bottle, depth=0.0)
        
        # Pick the bottle. Since it's lying and the destination is standing,
        # pick_for will choose a grasp (e.g. around the body) that permits 
        # both the current pose and the final standing pose.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)

        # Stand the bottle up using reorient.
        # The bottle's axis is defined by its rod record (a=foot, b=neck, u=unit vector a->b).
        if bottle.rod:
            u = bottle.rod.u
        else:
            u = bottle.axis
        
        # Robot wrist pitches in the radial plane (base to TCP).
        # Rotation angle theta: 0 is top-down, pi/2 is horizontal (pointing away from base).
        # If neck points away (u . r > 0), a positive rotation (towards base) lifts the neck.
        # If neck points towards (u . r < 0), a negative rotation lifts the neck.
        radial_vec = radial(bottle.center)
        dot_prod = np.dot(u, radial_vec)
        
        # We choose +/- 90 degrees to transition from lying (horizontal) to standing (vertical).
        angle = np.pi / 2.0 if dot_prod > 0 else -np.pi / 2.0
        
        # We reorient around the grip to avoid reachability issues with a world pivot.
        # The lift from pick_for already provides clearance from the table.
        res = reorient(r, held_bottle, angle=angle, pivot='grip')
        if res:
            # If 'unreachable', try the opposite sign just in case of a misunderstanding of the radial axis.
            res = reorient(r, held_bottle, angle=-angle, pivot='grip')
            if res:
                return s.fail(res)

        # Place the now-vertical bottle onto the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
