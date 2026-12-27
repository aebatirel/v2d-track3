from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle upright on the coaster, neck up.
    1. Remove the cube from the coaster.
    2. Pick the bottle.
    3. Position the bottle horizontally such that its foot is above the coaster center
       and the neck is pointing away from the robot base.
    4. Stand the bottle up by pivoting it 90 degrees around its foot.
    5. Lower the bottle onto the coaster.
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
        
        # Ensure the bottle is correctly identified (should be a long object/rod)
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
    # We pick it with a simple target to ensure a reliable grasp.
    # a simple place_at near the bottle's current position.
    pick_target = place_at(bottle.center, z=0.0)
    with step(r, 'pick_bottle') as s:
        held_bottle, why = pick_for(r, bottle, pick_target)
        if held_bottle is None:
            return s.fail(why)

    # Phase 4: Position and Stand the bottle
    with step(r, 'stand_bottle') as s:
        # Identify bottle geometry
        # bottle.rod.a is the foot (thicker end), bottle.rod.b is the neck (thinner end)
        # bottle.axis is the unit vector from foot to neck.
        bottle_len = bottle.length
        u_coaster = radial(coaster.center)
        az_coaster = np.arctan2(u_coaster[1], u_coaster[0])
        
        # Transition Pose:
        # We want the foot at coaster.center and the neck pointing away from the base.
        # The bottle's reference point (middle of body) will then be:
        ref_pos = coaster.center + (bottle_len / 2) * u_coaster
        z_trans = 0.06 # Safe height for reorientation
        
        # Use the robot's library to find the TCP pose for this target
        p, R = held_bottle.tcp_for(np.r_[ref_pos, z_trans], az_coaster)
        
        # Move to the transition position horizontally
        ok, off = r.move_line(p, R, T=2.0)
        if not ok:
            # If a straight line fails, we just attempt the reorient from where we are,
            # but it's better to be at the target.
            s.note(move_line_failed=True)
        
        # Pivot the bottle from its foot to a vertical position.
        # Foot is at coaster.center. Pitching the top towards the base (positive angle)
        # will lift the neck (which is pointing away from the base) upwards.
        foot_world_pt = np.r_[coaster.center, z_trans]
        res = reorient(r, held_bottle, angle=np.pi/2, pivot=foot_world_pt)
        if res:
            return s.fail(res)
        
        # Final placement: Lower the vertical bottle onto the coaster.
        # For a vertical bottle, the reference point is the center of the foot.
        dest_bottle = place_at(coaster.center, z=coaster.top)
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
