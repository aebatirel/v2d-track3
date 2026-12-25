from lib5 import *
import numpy as np

def find_neck_dir(bottle):
    """
    Analyzes the bottle's points to find which end is the narrower neck.
    Returns a unit vector along the bottle's axis pointing toward the neck.
    """
    if bottle.kind == 'lid':
        # In a lying bottle seen as a lid, the knob is the neck.
        v = np.array(bottle.knob.center) - np.array(bottle.center)
        return v / np.linalg.norm(v)
    
    # For other kinds, use the projection and radial distance of points.
    axis = np.array(bottle.axis)
    pts = bottle.P[:, :2] - np.array(bottle.center)
    proj = pts @ axis
    
    # Split points into two halves along the axis.
    half1 = pts[proj > 0]
    half2 = pts[proj < 0]
    
    def get_avg_radius(p):
        if len(p) == 0: return 1e6
        # Distance from point to axis in 2D: |p x axis|
        # Using np.cross on 2D vectors returns the scalar z-component.
        dist = np.abs(np.cross(p, axis))
        return np.mean(dist)
    
    # The end with the smaller average radius is the neck.
    if get_avg_radius(half1) < get_avg_radius(half2):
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
        
        # 1. Find Coaster: fixed round disc near [0.25, 0].
        coaster = sc.find('disc')
        if coaster is None:
            # Search for any round-ish part near the coaster center.
            best_p = None
            min_dist = 0.1
            for p in sc.all():
                dist = np.linalg.norm(p.center - np.r_[0.25, 0])
                if dist < min_dist:
                    if p.kind in ['disc', 'lid'] or (p.kind == 'block' and p.box and p.box.shape == 'round'):
                        min_dist = dist
                        best_p = p
            coaster = best_p
        
        if coaster is None:
            return s.fail('perception')
        
        # 2. Find Cube: small block on or very near the coaster.
        cube = sc.find('block', near=coaster, within=0.05)
        if cube is None:
            # Check for a block that is explicitly 'on' the coaster.
            for p in sc.all('block'):
                if p.on == coaster:
                    cube = p
                    break
        
        if cube is None:
            return s.fail('perception')
            
        # 3. Find Bottle: the longest part remaining on the table.
        bottle = None
        others = [p for p in sc.all() if p != coaster and p != cube]
        if others:
            # Use length as the primary identifier for the bottle.
            bottle = max(others, key=lambda p: p.length if hasattr(p, 'length') and p.length else 0)
        
        if bottle is None:
            return s.fail('perception')

    # Phase 2: Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        # Place the cube safely aside.
        cube_dest = place_aside(r, cube, dist=0.15)
        if cube_dest is None:
            return s.fail('unreachable')
        
        held_cube, why = pick_for(r, cube, cube_dest, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, cube_dest)
        if why:
            return s.fail(why)

    # Phase 3: Pick the bottle
    with step(r, 'pick_bottle') as s:
        # The final target is the coaster center.
        # Use a higher hover to give more room for the reorientation.
        bottle_dest = place_at(coaster.center, z=coaster.top, hover=0.15)
        
        # Grab the bottle's body.
        held, why = pick_for(r, bottle, bottle_dest, at='mid')
        if held is None:
            return s.fail(why)

    # Phase 4: Stand the bottle upright (neck up)
    with step(r, 'stand_up') as s:
        v_neck = find_neck_dir(bottle)
        
        # Current radial direction of the held part relative to the base.
        u_radial = np.array(held.where(r)[:2])
        norm = np.linalg.norm(u_radial)
        if norm > 1e-3:
            u_radial /= norm
        else:
            u_radial = np.r_[1.0, 0.0]
        
        # Calculate the necessary pitch angle to make the neck point UP.
        # If the neck points away from the base (dot > 0), a negative pitch rotates the front up.
        dot = v_neck @ u_radial
        angle = -np.pi / 2 if dot > 0 else np.pi / 2
        
        # Perform the reorientation while the part is still relatively away from the coaster.
        # Pivot at 'grip' rotates the part about the TCP.
        why = reorient(r, held, angle, pivot='grip', keep_above=0.02)
        if why:
            return s.fail(why)

    # Phase 5: Place the bottle on the coaster
    with step(r, 'place_bottle') as s:
        # Since we already reoriented the bottle to be vertical, 
        # put will carry it vertically to the coaster and lower it.
        why = put(r, held, bottle_dest)
        if why:
            return s.fail(why)

    return None
