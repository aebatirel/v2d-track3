from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Stand the bottle upright on the coaster, neck up.
    The bottle is lying on its side. A cube sits on the coaster and must be removed.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # Coaster is a flat round disc
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
            
        # The cube sits on the coaster. Find the block nearest the coaster center.
        cube = sc.find('block', near=coaster.center, within=0.06)
        # The bottle is the other block, it should have a 'rod' record.
        bottle = sc.find('block', exclude=cube)
        
        if cube is None or bottle is None:
            return s.fail('perception')
        
        if bottle.rod is None:
            # Swap if we misidentified them
            bottle, cube = cube, bottle
            if bottle.rod is None:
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
    with step(r, 'pick_bottle') as s:
        # Use the coaster center as the goal to help pick_for choose a reachable grasp
        dest_bottle = place_at(coaster.center, z=coaster.top)
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)

    # Phase 4: Align and Stand the bottle
    with step(r, 'stand_bottle') as s:
        # 1. Align the bottle axis with the radial plane of the coaster.
        # Coaster azimuth from the base.
        az_coaster = np.arctan2(coaster.center[1], coaster.center[0])
        
        # To make the foot (the end without the neck) the 'lip' (point nearest the base),
        # we want the bottle's axis to be aligned with the radial line, pointing away from the base.
        # Since the jaws of the SO-101 close across the axis, the grasp azimuth should be 
        # perpendicular to the bottle's axis.
        grasp_az = az_coaster + np.pi/2
        
        # Move the held bottle to this alignment.
        p, R = held_bottle.tcp_for(held_bottle.where(r), grasp_az)
        r.move_line(p, R, T=1.5)
        
        # 2. Pivot the bottle from its foot to a vertical position.
        # Because the bottle is now aligned radially (neck away from base), the foot 
        # is the point nearest the base (the 'lip').
        # A pitch of pi/2 (positive) turns the top (neck) towards the base, but since 
        # it's pivoting about the foot, it stands the neck upright.
        # Note: If u_world points away from base, positive angle tilts it "up" relative to the base.
        res = reorient(r, held_bottle, angle=np.pi/2, pivot='lip', to=np.r_[coaster.center, coaster.top])
        if res:
            return s.fail(res)
        
        # 3. Final placement on the coaster.
        # The bottle is now vertical. put() will lower it to the reference point.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

