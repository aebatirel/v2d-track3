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
        
        # Identify coaster. It can be a disc or a 'lid' (if the cube is on it).
        coaster = sc.find('disc')
        lid_part = sc.find('lid')
        
        if coaster is None and lid_part is not None:
            coaster = lid_part
        
        if coaster is None:
            return s.fail('perception')
        
        # Identify cube. 
        # If coaster is a 'lid', the lid identity covers the knob (cube).
        # Otherwise, look for a block near the coaster.
        cube = None
        if coaster == lid_part:
            cube = lid_part
        else:
            cube = sc.find('block', near=coaster, within=0.05)
            
        if cube is None:
            # Fallback: any block near the coaster.
            for b in sc.all('block'):
                if np.linalg.norm(b.center - coaster.center) < 0.05:
                    cube = b
                    break
        
        if cube is None:
            if coaster == lid_part:
                cube = lid_part
            else:
                return s.fail('perception')
        
        # Identify bottle. The longest block or a cup.
        all_blocks = sc.all('block')
        bottle = None
        max_len = -1
        for b in all_blocks:
            # Bottle is 7-8cm long. Cube is 2-2.4cm.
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
        
        # If cube was identified as a lid, pick_for defaults to grabbing the knob.
        # If it's a block, we use mid-height.
        if cube.kind == 'lid':
            held_cube, why = pick_for(r, cube, cube_dest)
        else:
            held_cube, why = pick_for(r, cube, cube_dest, at='mid')
            
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, cube_dest)
        if why:
            return s.fail(why)

    # Phase 3: Pick the bottle
    with step(r, 'pick_bottle') as s:
        # Determine the neck direction.
        v_neck = find_neck_dir(bottle)
        s.note(v_neck=v_neck)
        
        # Final target is the coaster center. Use a modest hover to ensure reachability.
        bottle_dest = place_at(coaster.center, z=coaster.top, hover=0.08)
        
        # Grab the bottle's body.
        held, why = pick_for(r, bottle, bottle_dest, at='mid')
        if held is None:
            return s.fail(why)

    # Phase 4: Stand the bottle upright
    with step(r, 'stand_up') as s:
        # The bottle's long axis is roughly radial because pick_for(block) picks across the short side.
        # We need to determine if the neck points away from or towards the base to choose the rotation.
        
        # Get the current radial vector from base to the bottle's center.
        curr_pos = held.where(r)
        u_radial = curr_pos[:2] / np.linalg.norm(curr_pos[:2])
        
        # Check if v_neck points away from or towards the base.
        neck_radial = v_neck @ u_radial
        
        # reorient(angle): angle > 0 turns the part's top (facing +z) towards the base.
        # If bottle is horizontal:
        # If v_neck is radial (points away), we rotate by -pi/2 to bring the far end (neck) up.
        # If v_neck is -radial (points towards base), we rotate by pi/2 to bring the near end (neck) up.
        if neck_radial > 0:
            angle = -np.pi / 2
        else:
            angle = np.pi / 2
            
        s.note(reorient_angle=angle)
        
        # Reorient the bottle. Pivot at grip to keep the center stable.
        # Use a safe keep_above to avoid hitting the table.
        why = reorient(r, held, angle, pivot='grip', keep_above=0.02)
        if why:
            return s.fail(why)

    # Phase 5: Place the bottle on the coaster
    with step(r, 'place_bottle') as s:
        # Reference point (underside/foot) goes to coaster top.
        why = put(r, held, bottle_dest)
        if why:
            return s.fail(why)

    return None

