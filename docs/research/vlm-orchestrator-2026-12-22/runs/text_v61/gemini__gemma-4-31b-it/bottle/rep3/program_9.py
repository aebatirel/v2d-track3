from lib61 import *
import numpy as np

def find_coaster(sc):
    """
    The coaster is a flat round disc. It might be seen as a 'disc' 
    or as a 'block' with 'shape' == 'round' and low height.
    """
    c = sc.find('disc')
    if c:
        return c
    blocks = sc.all(kind='block')
    for b in blocks:
        if b.box and b.box.shape == 'round' and b.top < 0.02:
            return b
    return None

def run(r, sk):
    """
    Task: Stand the bottle on the coaster, neck up, and move the cube off.
    
    Strategy:
    1. Detect the scene. Handle the case where cube and coaster are merged as a 'lid'.
    2. Move the cube away from the coaster.
    3. Identify the bottle and determine the neck direction.
    4. Pick the bottle and reorient it to be vertical (neck up).
    5. Place it on the coaster.
    """
    
    with step(r, 'initial_perception') as s:
        sc = see(r)
        
        # The cube sitting on the coaster is often detected as a 'lid' (knob=cube, plate=coaster)
        lid = sc.find('lid')
        coaster = find_coaster(sc)
        cube = None
        
        if lid:
            # In a 'lid' detection, the part itself often refers to the combined object
            # or the knob. We treat it as the cube to be moved.
            cube = lid
            # If a separate disc wasn't found, the lid's plate is the coaster.
            if coaster is None:
                # We can't use a 'dummy' object in avoid=[...], 
                # so we use the center point of the lid.
                coaster_center = lid.center
            else:
                coaster_center = coaster.center
        else:
            if coaster is None:
                return s.fail('perception')
            coaster_center = coaster.center
            # Look for a small block on or near the coaster
            cube = sc.find('block', near=coaster, within=0.05)

    # Phase 1: Remove the cube from the coaster
    if cube is not None:
        with step(r, 'clear_coaster') as s:
            # Use the center point for avoid to prevent TypeError
            dest_cube = place_aside(r, cube, avoid=[coaster_center], dist=0.15)
            if dest_cube is None:
                return s.fail('unreachable')
            
            held_cube, why = pick_for(r, cube, dest_cube)
            if held_cube is None:
                return s.fail(why)
            
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)

    # Phase 2: Stand the bottle upright on the coaster
    with step(r, 'bottle_perception') as s:
        sc = see(r)
        # Re-identify coaster now that it's cleared
        coaster_now = find_coaster(sc)
        if coaster_now is None:
            # If still not found, use the previous known center to create a place
            # though place_on requires a Part. We'll try to find it again.
            return s.fail('perception')
        
        # The bottle is the longest part that isn't the coaster or the moved cube.
        all_parts = sc.parts
        bottle = None
        max_len = -1
        for p in all_parts:
            if p == coaster_now:
                continue
            # Bottle is roughly 9-10cm long (body + neck)
            if p.length < 0.06:
                continue
            if p.length > max_len:
                max_len = p.length
                bottle = p
        
        if bottle is None:
            return s.fail('perception')

    with step(r, 'stand_bottle') as s:
        # 1. Determine the neck direction.
        # The neck is the narrower end.
        pts_xy = np.array([p[:2] for p in bottle.P])
        center_xy = np.array(bottle.center)
        axis_xy = np.array(bottle.axis)
        
        # Project points onto the axis to split the bottle into two halves
        projs = np.dot(pts_xy - center_xy, axis_xy)
        
        def get_avg_radius(mask):
            if not np.any(mask): return float('inf')
            half_pts = pts_xy[mask]
            diff = half_pts - center_xy
            # Project points onto the plane perpendicular to the axis
            proj_on_axis = np.outer(np.dot(diff, axis_xy), axis_xy)
            perp = diff - proj_on_axis
            return np.mean(np.linalg.norm(perp, axis=1))

        rad_pos = get_avg_radius(projs > 0)
        rad_neg = get_avg_radius(projs < 0)
        
        # The neck direction is the one with the smaller average radius
        v_neck = axis_xy if rad_pos < rad_neg else -axis_xy
        
        # 2. Plan the destination on the coaster
        dest_bottle = place_on(coaster_now, bottle)
        
        # 3. Pick the bottle
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # 4. Reorient to vertical (neck up).
        # The arm's direction is from base to TCP.
        tcp_pos = r.tcp()
        v_arm = np.array(tcp_pos[:2])
        v_arm /= np.linalg.norm(v_arm)
        
        # S > 0 if neck points away from the robot base
        S = np.dot(v_neck, v_arm)
        
        # Based on SO-101 geometry:
        # If neck is away (S > 0), a pitch of pi/2 rotates the far end up.
        # If neck is near (S < 0), a pitch of -pi/2 rotates the near end up.
        tilt_angle = np.pi/2 if S > 0 else -np.pi/2
        
        # Lift and reorient
        why = reorient(r, held_bottle, tilt_angle, pivot='grip')
        if why:
            return s.fail(why)
        
        # 5. Place the bottle upright on the coaster.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None

