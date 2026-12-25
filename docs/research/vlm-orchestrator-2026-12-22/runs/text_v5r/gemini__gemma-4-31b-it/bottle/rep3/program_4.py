from lib5 import *
import numpy as np

def find_neck_dir(bottle):
    """
    Analyzes the bottle's points to find which end is the narrower neck.
    Returns a unit vector along the bottle's axis pointing toward the neck.
    """
    pts = bottle.P
    center = bottle.center
    axis = bottle.axis
    
    # Project points onto the bottle's axis to separate the two ends
    rel_pts = pts[:, :2] - center
    proj = rel_pts @ axis
    
    mask = proj > 0
    pts_plus = pts[mask]
    pts_minus = pts[~mask]
    
    def get_width(p, m):
        if len(p) == 0: return 1e6
        # Distance of points from the long axis (in xy plane)
        # Projecting rel_p onto the axis and subtracting from total magnitude
        rel_p = p[:, :2] - center
        dist_sq = np.sum(rel_p**2, axis=1) - (rel_p @ axis)**2
        return np.mean(np.sqrt(np.maximum(dist_sq, 0)))
    
    if get_width(pts_plus, mask) < get_width(pts_minus, ~mask):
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
        
        # Coaster is a flat round disc.
        coaster = sc.find('disc')
        if coaster is None:
            # Fallback for various identifications
            all_blocks = sc.all('block')
            for b in all_blocks:
                if b.box and b.box.shape == 'round' and 0.05 < b.radius < 0.07:
                    coaster = b
                    break
        
        if coaster is None:
            # If it's seen as a lid (cube on coaster), identify it
            coaster = sc.find('lid')
            
        if coaster is None:
            return s.fail('perception')
        
        # Bottle is typically the longest block.
        all_blocks = sc.all('block')
        bottle = None
        max_len = -1
        for b in all_blocks:
            # Exclude things that are clearly not the bottle (like the cube)
            if b.length > max_len and b.length > 0.06:
                max_len = b.length
                bottle = b
        
        if bottle is None:
            bottle = sc.find('cup')
            
        if bottle is None:
            return s.fail('perception')
        
        # Cube is the part on the coaster.
        cube = None
        if coaster.kind == 'lid':
            # For a lid, the knob is the cube. We want the part that is the knob.
            # We'll try to find the block that is on the lid (since a lid is a block).
            # Actually, a lid is a specialized part. We'll treat it as the cube target.
            cube = coaster
        else:
            cube = sc.find('block', near=coaster, within=0.05)
            
        if cube is None:
            return s.fail('perception')

    # Phase 2: Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        # Use a generic place_aside for the cube.
        cube_dest = place_aside(r, cube, dist=0.1)
        if cube_dest is None:
            return s.fail('unreachable')
        
        # Force a mid-height grasp for the cube to avoid 'lid' logic issues.
        held_cube, why = pick_for(r, cube, cube_dest, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, cube_dest)
        if why:
            return s.fail(why)

    # Phase 3: Stand the bottle on the coaster
    with step(r, 'prepare_bottle') as s:
        v_neck = find_neck_dir(bottle)
        s.note(v_neck=v_neck)
        
        # The final destination is the coaster.
        # We specify orient=('axis', ...) to ensure the bottle is aligned with the arm's radial plane.
        # This is crucial for the wrist pitch (reorient) to work predictably.
        coaster_az = np.arctan2(coaster.center[1], coaster.center[0])
        # Reference point for standing bottle is the middle of the foot.
        bottle_dest = place_at(coaster.center, z=coaster.top, orient=('axis', coaster_az))
        
    with step(r, 'pick_bottle') as s:
        held, why = pick_for(r, bottle, bottle_dest)
        if held is None:
            return s.fail(why)

    with step(r, 'stand_up') as s:
        # To ensure reachability of the 90-deg turn, move to a safe distance.
        #- a point roughly 20cm from the base, aligned with the coaster azimuth.
        transition_xy = np.array([0.20 * np.cos(coaster_az), 0.20 * np.sin(coaster_az)])
        r.move_line(np.r_[transition_xy, 0.15], topdown_R(coaster_az), T=2.0)
        
        # Determine if neck is radial-near or radial-far.
        # Current radial vector.
        u_radial = np.array([np.cos(coaster_az), np.sin(coaster_az)])
        neck_radial = v_neck @ u_radial
        
        # Reorient logic:
        # Positive pitch (theta > 0) rotates the part's top towards the base.
        # This means the end pointing AWAY from the base moves DOWN, 
        # and the end pointing TOWARDS the base moves UP.
        # We want the neck to move UP.
        if neck_radial > 0:
            # Neck is away from base. To move it up, we need negative pitch.
            angle = -np.pi / 2
        else:
            # Neck is towards base. To move it up, we need positive pitch.
            angle = np.pi / 2
            
        s.note(reorient_angle=angle)
        why = reorient(r, held, angle, pivot='grip', keep_above=0.02)
        if why:
            return s.fail(why)

    with step(r, 'place_bottle') as s:
        # The bottle is now vertical. Put it on the coaster.
        # We reuse bottle_dest, but the z is the foot height.
        why = put(r, held, bottle_dest)
        if why:
            return s.fail(why)

    return None

