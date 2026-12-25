from lib61 import *
import numpy as np

def run(r, sk):
    """
    Task: Stand the bottle on the coaster, neck up, and move the cube off.
    
    Strategy:
    1. Perceive the scene: find the coaster (disc), the cube (block on coaster), 
       and the bottle (the longest block).
    2. Clear the coaster: pick up the cube and place it aside.
    3. Stand the bottle:
       - Determine the direction of the neck based on the points of the part.
       - Pick the bottle.
       - Reorient the bottle from lying on its side to standing vertical.
       - Use the relation between the neck direction and the robot's base to 
         ensure the neck ends up pointing upwards.
       - Place the bottle upright on the coaster.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        # Coaster is a fixed flat round disc
        coaster = sc.find('disc')
        if coaster is None:
            return s.fail('perception')
        
        # Cube is a block on the coaster
        cube = sc.find('block', near=coaster, within=0.05)
        if cube is None:
            return s.fail('perception')
        
        # Bottle is lying on its side, so it's seen as a long block
        blocks = sc.all(kind='block')
        bottle = None
        for b in blocks:
            if b != cube:
                if bottle is None or b.length > bottle.length:
                    bottle = b
        if bottle is None:
            return s.fail('perception')

    # Phase 1: Remove the cube from the coaster
    with step(r, 'clear_coaster') as s:
        # Move the cube aside, ensuring we don't place it back on the coaster
        dest_cube = place_aside(r, cube, avoid=[coaster])
        if dest_cube is None:
            return s.fail('unreachable')
            
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # Phase 2: Stand the bottle upright on the coaster
    with step(r, 'stand_bottle') as s:
        # 1. Determine which end of the bottle is the neck
        # The neck is narrower than the body. We check the average distance 
        # of points from the long axis at each end.
        pts = bottle.P
        axis = bottle.axis  # xy unit vector of the long side
        center = bottle.center
        
        # Project points onto the axis to split into two ends
        proj = [np.dot(p - center, axis) for p in pts]
        # Calculate squared distance from the long axis for each point
        dist_sq = [np.sum((p - center - np.dot(p - center, axis) * axis)**2) for p in pts]
        
        pos_dist = [dist_sq[i] for i in range(len(proj)) if proj[i] > 0]
        neg_dist = [dist_sq[i] for i in range(len(proj)) if proj[i] < 0]
        
        if not pos_dist or not neg_dist:
            # Fallback if points are not well distributed
            neck_dir = axis
        else:
            # The narrower end (smaller distance to axis) is the neck
            neck_dir = axis if np.mean(pos_dist) < np.mean(neg_dist) else -axis
        
        # 2. Plan the placement on the coaster
        # place_on for a block uses the center of the underside (the foot)
        dest_bottle = place_on(coaster, bottle)
        
        # Pick the bottle. pick_for selects a grasp that can reach the destination.
        # For a lying bottle to stand, it will likely choose a grasp across the body.
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # 3. Reorient the bottle to be vertical (neck-up)
        # The wrist pitch (reorient) tilts the part's long axis if the bottle is radial.
        # A positive angle turns the part's top towards the base, which lifts the 
        # end of the object furthest from the robot.
        # So if the neck is pointing away from the base, we tilt by pi/2.
        vec_to_bottle = np.array(bottle.center) # Vector from robot base (0,0) to bottle
        dot = np.dot(neck_dir, vec_to_bottle)
        tilt_angle = np.pi/2 if dot > 0 else -np.pi/2
        
        # Tilt the bottle from horizontal to vertical
        why = reorient(r, held_bottle, tilt_angle, pivot='grip')
        if why:
            return s.fail(why)
        
        # 4. Place the bottle on the coaster
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

