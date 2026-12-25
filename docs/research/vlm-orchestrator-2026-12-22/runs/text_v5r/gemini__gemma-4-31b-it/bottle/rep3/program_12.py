from lib5 import *
import numpy as np

def find_neck_dir(part):
    """
    Finds the unit vector along the bottle's axis pointing toward the neck.
    The bottle can be seen as a 'lid' (knob is neck), a 'block', or a stack of blocks.
    """
    if part.kind == 'lid':
        # The knob is the neck.
        v = np.array(part.knob.center) - np.array(part.center)
        norm = np.linalg.norm(v)
        return v / norm if norm > 1e-3 else np.r_[1.0, 0.0]

    if part.kind == 'block':
        axis = np.array(part.axis)
        pts = part.P[:, :2] - np.array(part.center)
        proj = pts @ axis
        
        # Split points into two halves along the axis.
        half1 = pts[proj > 0]
        half2 = pts[proj < 0]
        
        def get_avg_radius(p):
            if len(p) == 0: return 1e6
            # Distance from point to axis in 2D: |p x axis|
            dist = np.abs(np.cross(p, axis))
            return np.mean(dist)
        
        if get_avg_radius(half1) < get_avg_radius(half2):
            return axis
        else:
            return -axis
            
    return np.r_[1.0, 0.0]

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster and stand a bottle upright (neck up) on the coaster.
    
    Key Insight from traces:
    1. The coaster (disc) + cube (block) are often perceived as a single 'lid' part, 
       where the cube is the 'knob'.
    2. picking a 'lid' part naturally grasps the knob (the cube), allowing it to be removed 
       without moving the fixed coaster.
    3. The bottle is usually a 'block'.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The coaster+cube is likely seen as a 'lid'.
        coaster_cube = sc.find('lid')
        if coaster_cube is None:
            # Fallback: find the roundest part near the expected coaster location [0.25, 0].
            best_p = None
            min_dist = 0.1
            for p in sc.all():
                d = np.linalg.norm(p.center - np.r_[0.25, 0])
                if d < min_dist:
                    if p.kind in ['disc', 'lid'] or (p.kind == 'block' and p.box and p.box.shape == 'round'):
                        min_dist = d
                        best_p = p
            coaster_cube = best_p
            
        if coaster_cube is None:
            return s.fail('perception')
            
        # The bottle is the largest remaining part.
        bottle = None
        others = [p for p in sc.all() if p != coaster_cube]
        if others:
            # Bottle is likely the longest part.
            bottle = max(others, key=lambda p: p.length if hasattr(p, 'length') and p.length else 0)
        
        if bottle is None:
            return s.fail('perception')

    # Phase 2: Clear the cube from the coaster
    with step(r, 'clear_cube') as s:
        # Place the cube aside. Since it's the knob of the 'lid', pick_for will grab it.
        cube_dest = place_aside(r, coaster_cube, dist=0.15)
        if cube_dest is None:
            return s.fail('unreachable')
        
        # For a 'lid', pick_for defaults to the knob.
        held_cube, why = pick_for(r, coaster_cube, cube_dest)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, cube_dest)
        if why:
            return s.fail(why)

    # Phase 3: Stand the bottle on the coaster
    with step(r, 'place_bottle') as s:
        # Look again to get fresh coordinates for the bottle and coaster.
        sc = see(r)
        bottle = sc.find('block') or sc.find('lid')
        coaster = sc.find('disc') or sc.find('lid') # the empty coaster might be a disc now
        
        if bottle is None or coaster is None:
            # Fallback to IDs from first look.
            # We use the IDs because parts maintain them across looks.
            # But since we are in a new loop, we'll try to find by size.
            all_p = sc.all()
            if not all_p: return s.fail('perception')
            bottle = max(all_p, key=lambda p: p.length if hasattr(p, 'length') and p.length else 0)
            coaster = sc.find('disc') or sc.find('lid') or all_p[0]

        # Goal: bottle foot at coaster center, standing upright.
        bottle_dest = place_at(coaster.center, z=coaster.top, hover=0.15)
        
        held_bottle, why = pick_for(r, bottle, bottle_dest, at='mid')
        if held_bottle is None:
            return s.fail(why)
        
        # Calculate neck direction and reorient to stand upright.
        v_neck = find_neck_dir(bottle)
        
        # Get radial vector from base to the held bottle.
        u_radial = np.array(held_bottle.where(r)[:2])
        norm = np.linalg.norm(u_radial)
        u_radial = u_radial / norm if norm > 1e-3 else np.r_[1.0, 0.0]
        
        # reorient angle: >0 turns top towards base.
        # If neck points away (dot > 0), angle = pi/2 makes it point UP.
        # If neck points towards base (dot < 0), angle = -pi/2 makes it point UP.
        dot = v_neck @ u_radial
        angle = np.pi / 2 if dot > 0 else -np.pi / 2
        
        why = reorient(r, held_bottle, angle, pivot='grip', keep_above=0.02)
        if why:
            return s.fail(why)
            
        why = put(r, held_bottle, bottle_dest)
        if why:
            return s.fail(why)

    return None
