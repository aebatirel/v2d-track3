from lib5 import *
import numpy as np

def find_neck_dir(bottle):
    """
    Analyzes the bottle's points to find which end is the narrower neck.
    Returns a unit vector along the bottle's axis pointing toward the neck.
    """
    pts = bottle.P
    if len(pts) == 0:
        return bottle.axis
    
    center = bottle.center
    axis = bottle.axis
    
    # Project points onto the bottle's axis to separate the two ends
    rel_pts = pts[:, :2] - center
    proj = rel_pts @ axis
    
    mask = proj > 0
    pts_plus = pts[mask]
    pts_minus = pts[~mask]
    
    def get_width(p):
        if len(p) == 0: return 1e6
        # Distance of points from the long axis in xy plane
        rel_p = p[:, :2] - center
        dist_sq = np.sum(rel_p**2, axis=1) - (rel_p @ axis)**2
        return np.mean(np.sqrt(np.maximum(dist_sq, 0)))
    
    # The end with the smaller width is the neck
    if get_width(pts_plus) < get_width(pts_minus):
        return axis
    else:
        return -axis

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster and stand a bottle upright (neck up) on the coaster.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The coaster is a flat round disc. It might be seen as a 'lid' 
        # if the cube is perceived as a knob on top of it.
        coaster = sc.find('disc')
        if coaster is None:
            coaster = sc.find('lid')
        
        if coaster is None:
            return s.fail('perception')
        
        # Identify the cube. It is a block sitting on the coaster.
        # If the coaster is a lid, the cube is the knob.
        cube = None
        if coaster.kind == 'lid':
            # Create a dummy block for the cube based on the lid's knob
            # but we can just use the lid object as a proxy for pick_for
            cube = coaster
        else:
            cube = sc.find('block', near=coaster, within=0.05)
            
        if cube is None:
            return s.fail('perception')
            
        # Identify the bottle. It is a long block or a cup lying on its side.
        bottle = None
        all_blocks = sc.all('block')
        max_len = -1
        for b in all_blocks:
            # Bottle is 7-8cm long. Cube is ~2cm.
            if b.length > max_len and b.length > 0.05:
                max_len = b.length
                bottle = b
        if bottle is None:
            bottle = sc.find('cup')
        if bottle is None:
            return s.fail('perception')

    # Phase 2: Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        cube_dest = place_aside(r, cube, dist=0.15)
        if cube_dest is None:
            return s.fail('unreachable')
        
        # For a 'lid' object, pick_for targets the knob.
        # Try 'top' to ensure the cube is grasped securely.
        pick_at = 'top' if coaster.kind == 'lid' else 'mid'
        held_cube, why = pick_for(r, cube, cube_dest, at=pick_at)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, cube_dest)
        if why:
            return s.fail(why)

    # Phase 3: Pick the bottle
    with step(r, 'pick_bottle') as s:
        # Target is the coaster center.
        # The bottle's foot goes on coaster.top.
        bottle_dest = place_at(coaster.center, z=coaster.top, hover=0.05)
        
        # Grab the bottle's body mid-height.
        held, why = pick_for(r, bottle, bottle_dest, at='mid')
        if held is None:
            return s.fail(why)

    # Phase 4: Stand the bottle upright
    with step(r, 'stand_up') as s:
        # Determine the neck direction from the bottle's geometry.
        v_neck = find_neck_dir(bottle)
        
        # Current position of the bottle.
        curr_pos = held.where(r)
        u_radial = curr_pos[:2] / np.linalg.norm(curr_pos[:2])
        
        # Neck direction relative to the arm's radial axis.
        # Positive = neck points away from base, Negative = towards base.
        neck_radial = v_neck @ u_radial
        
        # reorient(r, held, angle, pivot='grip', to=None)
        # Positive angle turns the part's top towards the base.
        # If neck points away (neck_radial > 0), we want to tilt the away end UP.
        # A negative angle should do this.
        if neck_radial > 0:
            angle = -np.pi / 2
        else:
            angle = np.pi / 2
            
        # To avoid IK failures, move the bottle to the target (the coaster)
        # while performing the rotation.
        why = reorient(r, held, angle, pivot='grip', to=coaster.center, keep_above=0.02)
        if why:
            return s.fail(why)

    # Phase 5: Place the bottle on the coaster
    with step(r, 'place_bottle') as s:
        # Put the bottle down at the coaster's center.
        # Since we've already moved the pivot in reorient, it's already over the target.
        why = put(r, held, bottle_dest)
        if why:
            return s.fail(why)

    return None
