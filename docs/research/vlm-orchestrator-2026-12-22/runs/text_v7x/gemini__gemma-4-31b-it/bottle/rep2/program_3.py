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
        
        # The bottle is a block, and we identify it by its length or 'rod' record.
        bottle = None
        for p in sc.all('block', exclude=[cube]):
            # In the provided API, a lying round part is a block with a 'rod' record.
            if p.rod is not None or hasattr(p, 'axis'):
                bottle = p
                break
        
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

        # 1. Target geometry
        v = radial(coaster.center)
        radial_az = np.arctan2(v[1], v[0])
        
        # Reference point for a standing bottle is the middle of its foot.
        # place_on provides a Place on top of the coaster.
        dest_bottle = place_on(coaster, bottle, orient=('axis', radial_az))
        
        # 2. Pick the bottle
        # To ensure the bottle can be stood up by pitching (reorient), its axis
        # must be aligned radially to the robot base.
        # The jaws should close square to the axis, so jaw_az = radial_az + pi/2.
        held_bottle, why = pick_for(r, bottle, dest_bottle, az=radial_az + np.pi/2)
        if held_bottle is None:
            return s.fail(why)

        # 3. Determine rotation angle for "neck up"
        # bottle.axis is the unit vector along the bottle's long axis.
        # In the rod record, it's foot -> neck.
        u = bottle.axis if bottle.axis is not None else np.r_[0,0]
        if np.linalg.norm(u) < 0.1: # Fallback to center-based axis
            u = (bottle.center - bottle.center) # This is just a placeholder
            # If axis is missing, we try to derive it from the rod ends if available
            if hasattr(bottle, 'end_a') and hasattr(bottle, 'end_b'):
                u = (np.array(bottle.end_b) - np.array(bottle.end_a))
                u = u / np.linalg.norm(u)
            else:
                # Use the generic length axis
                u = bottle.axis if bottle.axis is not None else v
        
        # If neck (u) points away from base (v), pitch positive to lift neck.
        # If neck points towards base, pitch negative to lift neck.
        dot = np.dot(u, v)
        angle = np.pi / 2.0 if dot > 0 else -np.pi / 2.0
        
        # 4. Move and Stand Up
        # Reorient is performed while moving the TCP to the target location.
        # We keep it high (z=0.15) to avoid hitting the coaster during the turn.
        res = reorient(r, held_bottle, angle=angle, to=np.r_[dest_bottle.xy, 0.15], pivot='grip')
        if res:
            # If unreachable, we attempt a last-ditch effort with the opposite sign
            res = reorient(r, held_bottle, angle=-angle, to=np.r_[dest_bottle.xy, 0.15], pivot='grip')
            if res:
                return s.fail(res)

        # 5. Place the now-vertical bottle on the coaster.
        # Put will handle the final alignment and descent.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

