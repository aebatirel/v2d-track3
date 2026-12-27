from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle upright on the coaster, neck up.
    1. Remove the cube from the coaster.
    2. Pick the bottle.
    3. Position the bottle horizontally such that its foot is above the coaster.
    4. Stand the bottle up by pivoting around its foot.
    5. Place the bottle on the coaster.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # Coaster is a flat round disc
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
            
        # Cube is the block on the coaster. Bottle is the other block.
        cube = sc.find('block', near=coaster.center, within=0.06)
        bottle = sc.find('block', exclude=cube)
        
        if cube is None or bottle is None:
            return s.fail('perception')
        
        # Ensure we correctly identified the bottle (it should be a rod/long)
        if bottle.rod is None:
            if cube.rod is not None:
                bottle, cube = cube, bottle
            else:
                return s.fail('perception')

    # Phase 2: Remove the cube from the coaster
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

    # Phase 3: Pick the bottle
    # We use a destination for the standing bottle to find a good grasp.
    dest_bottle = place_at(coaster.center, z=coaster.top)
    
    with step(r, 'pick_bottle') as s:
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)

    # Phase 4: Stand the bottle
    with step(r, 'stand_bottle') as s:
        # 1. Calculate geometry for positioning
        az_coaster = np.arctan2(coaster.center[1], coaster.center[0])
        bottle_len = bottle.length
        
        # Position the bottle so the foot is exactly above the coaster center.
        # To keep the center within reachable range (~12-25cm), 
        # and since the coaster is at ~25cm, we place the center 
        # closer to the base than the foot.
        # Foot: coaster.center, Center: coaster.center - (len/2) * radial
        center_pos = coaster.center - 0.5 * bottle_len * radial(coaster.center)
        
        # 2. Move to a high, safe transition position
        z_trans = 0.15
        p, R = held_bottle.tcp_for(np.r_[center_pos, z_trans], az_coaster)
        r.move_line(p, R, T=1.5)
        
        # 3. Pivot the bottle from its foot to a vertical position.
        # The foot is currently at [coaster.center, z_trans].
        foot_world_pt = np.r_[coaster.center, z_trans]
        
        # Use an explicit world point for the pivot to avoid 'lip' ambiguity.
        # Angle pi/2 stands it up. Since the neck is further from the base than
        # the foot in this configuration (center is closer), it will stand neck-up.
        res = reorient(r, held_bottle, angle=np.pi/2, pivot=foot_world_pt)
        if res:
            # If a simple reorient fails, try moving slightly closer/higher
            s.note(reorient_failed=res)
            return s.fail(res)
        
        # 4. Final placement on the coaster.
        # The bottle is now vertical; put() will lower it to the coaster surface.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

