from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: stand the bottle on the coaster.
    1. Remove the cube from the coaster.
    2. Pick the bottle and stand it upright on the coaster (neck up).
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # The coaster is a flat round disc fixed to the table.
        coaster = sc.find('disc')
        # The bottle and cube are block-like.
        # The bottle is a long round part (block with rod record).
        all_blocks = sc.all('block')
        if coaster is None or len(all_blocks) < 2:
            return s.fail('perception')
        
        bottle = None
        cube = None
        for b in all_blocks:
            if b.rod is not None:
                bottle = b
            elif b.length < 0.03: # Cube is approx 2.2 cm
                cube = b
        
        # Fallback: identify by position relative to coaster
        if bottle is None or cube is None:
            for b in all_blocks:
                if b.on == coaster:
                    cube = b
                else:
                    bottle = b
        
        if bottle is None or cube is None:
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

    # Refresh scene to get accurate positions
    with step(r, 'perception_refresh') as s:
        sc = see(r)
        coaster = sc.find('disc')
        # Find the bottle again among blocks
        bottle = None
        for b in sc.all('block'):
            if b.rod is not None:
                bottle = b
                break
        if coaster is None or bottle is None:
            return s.fail('perception')

    # Phase 3: Pick the bottle
    with step(r, 'pick_bottle') as s:
        # We want to put the bottle on the coaster.
        # Reference point for a rod is the middle.
        # We define the final destination to help pick_for find a compatible grasp.
        dest_bottle = place_at(coaster.center, z=coaster.top, orient=None)
        
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)

    # Phase 4: Stand the bottle upright
    with step(r, 'stand_bottle') as s:
        # 1. Align bottle axis with the arm's radial plane.
        az_coaster = np.arctan2(coaster.center[1], coaster.center[0])
        turn_to(held_bottle, 'axis', az_coaster)
        
        # 2. Calculate the world vector of the bottle axis (foot to neck).
        # bottle.rod.u is the unit vector from foot to neck as seen initially.
        phi_bottle = np.arctan2(bottle.rod.u[1], bottle.rod.u[0])
        # turn_to aligns the axis to az_coaster (closest fit).
        diff = np.arctan2(np.sin(az_coaster - phi_bottle), np.cos(az_coaster - phi_bottle))
        u_aligned_with_r = abs(diff) < np.pi/2
        
        u_world = np.r_[np.cos(az_coaster), np.sin(az_coaster), 0] * (1 if u_aligned_with_r else -1)
        
        # 3. Determine the foot position.
        # Middle of the rod is the reference point. Foot is at -length/2 * u_world.
        foot_now = held_bottle.where(r) - (bottle.length / 2.0) * u_world
        
        # 4. Pitch the bottle from horizontal to vertical.
        # If aligned with r, +pi/2 pitch tilts the neck up.
        angle = np.pi / 2.0 if u_aligned_with_r else -np.pi / 2.0
        
        # Pivot the bottle from its foot to the center of the coaster top.
        res = reorient(r, held_bottle, angle=angle, pivot=foot_now, to=np.r_[coaster.center, coaster.top])
        if res:
            return s.fail(res)
        
        # 5. Lower the bottle.
        # The foot is already at coaster.top, but we use put to finalize and let go.
        # We use a place_at with orient=None to preserve the vertical orientation.
        dest_final = place_at(coaster.center, z=coaster.top, orient=None)
        why = put(r, held_bottle, dest_final)
        if why:
            return s.fail(why)
        
    return None

