from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle upright on the coaster, neck up.
    1. Remove the cube from the coaster.
    2. Pick the bottle.
    3. Align the bottle radially (neck away from base).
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
            # Try to swap if they were misidentified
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
    # We define a destination that represents the bottle standing on the coaster.
    # The reference point for a standing bottle is its foot.
    dest_bottle = place_at(coaster.center, z=coaster.top)
    
    with step(r, 'pick_bottle') as s:
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)

    # Phase 4: Stand the bottle
    with step(r, 'stand_bottle') as s:
        # 1. Align the bottle axis to be radial (pointing away from the base).
        # This ensures the foot (the end without the neck) is the 'lip' (closest to base).
        az_coaster = np.arctan2(coaster.center[1], coaster.center[0])
        
        # To align the bottle axis with az_coaster, the grasp (jaws) must be perpendicular to it.
        grasp_az = az_coaster + np.pi / 2
        
        # Move to the alignment before tilting.
        p, R = held_bottle.tcp_for(held_bottle.where(r), grasp_az)
        r.move_line(p, R, T=1.5)
        
        # 2. Lift the bottle to give the arm more room for the IK during reorient.
        # The previous failure was likely due to the TCP being too low for a 90-deg pitch.
        r.lift(0.06)
        
        # 3. Pivot the bottle from its foot to a vertical position.
        # pivot='lip' is the point of the held part nearest the base.
        # With the neck pointing away, the lip is the foot.
        # An angle of pi/2 stands the part up (if aligned radially).
        res = reorient(r, held_bottle, angle=np.pi/2, pivot='lip', to=np.r_[coaster.center, coaster.top])
        if res:
            return s.fail(res)
        
        # 4. Final placement on the coaster.
        # The bottle is now vertical; put() will lower it to the coaster surface.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

