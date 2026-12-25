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
    1. Identify coaster and cube. If the cube is on the coaster, they might be seen as a 'lid'.
    2. Remove the cube from the coaster.
    3. Identify the bottle as the longest part that is not the coaster or cube.
    4. Determine the bottle's neck direction by analyzing the widths of the two halves.
    5. Pick the bottle, reorient it to be vertical (neck up), and place it on the coaster.
    """
    
    with step(r, 'perception_initial') as s:
        sc = see(r)
        
        # Identify coaster and cube
        # A cube on a coaster is often seen as a 'lid' (knob=cube, plate=coaster)
        lid = sc.find('lid')
        coaster = None
        cube = None
        
        if lid:
            # The 'lid' part represents the combined object.
            # We treat it as the cube for the purpose of picking it up.
            cube = lid
            coaster = find_coaster(sc) # Try to find the plate part separately if possible
            # Note: if find_coaster fails, we can't easily get the coaster's center from the lid,
            # but the lid's plate usually defines the coaster.
        else:
            coaster = find_coaster(sc)
            if coaster:
                # Look for a block near the coaster
                cube = sc.find('block', near=coaster, within=0.05)
        
        if coaster is None:
            # If we found a lid, we can treat the lid as the coaster's location
            if lid:
                # The coaster's center is the lid's center
                # We create a dummy object to act as the coaster for place_on
                class DummyPart:
                    def __init__(self, lid):
                        self.center = lid.center
                        self.top = lid.knob.base_top
                        self.kind = 'block'
                coaster = DummyPart(lid)
            else:
                return s.fail('perception')

    # Phase 1: Remove the cube from the coaster
    if cube is not None:
        with step(r, 'clear_coaster') as s:
            dest_cube = place_aside(r, cube, avoid=[coaster], dist=0.1)
            if dest_cube is None:
                return s.fail('unreachable')
            
            held_cube, why = pick_for(r, cube, dest_cube)
            if held_cube is None:
                return s.fail(why)
            
            why = put(r, held_cube, dest_cube)
            if why:
                return s.fail(why)

    # Phase 2: Stand the bottle upright on the coaster
    with step(r, 'perception_bottle') as s:
        sc = see(r)
        # Re-identify coaster
        coaster_now = find_coaster(sc)
        if coaster_now is None:
            # Fallback to the dummy coaster if we had one
            if hasattr(coaster, 'center'):
                coaster_now = coaster
            else:
                return s.fail('perception')
        
        # Find the bottle: the longest part that isn't the coaster or cube
        # We look at all parts because it might be a 'block' or 'cup'
        all_parts = sc.parts
        bottle = None
        max_len = -1
        for p in all_parts:
            if p == coaster_now:
                continue
            # Skip small parts (like the cube we just moved)
            if p.length < 0.05:
                continue
            if p.length > max_len:
                max_len = p.length
                bottle = p
        
        if bottle is None:
            return s.fail('perception')

    with step(r, 'stand_bottle') as s:
        # 1. Identify the neck of the bottle.
        # The neck is the narrower end of the cylinder.
        pts_xy = np.array([p[:2] for p in bottle.P])
        center_xy = np.array(bottle.center)
        axis_xy = np.array(bottle.axis)
        
        # Project points onto the bottle's axis to split it into two halves
        projs = np.dot(pts_xy - center_xy, axis_xy)
        
        def get_avg_radius(mask):
            if not np.any(mask): return float('inf')
            half_pts = pts_xy[mask]
            diff = half_pts - center_xy
            # Project points onto plane perpendicular to axis: perp = diff - (diff . axis) * axis
            proj_on_axis = np.outer(np.dot(diff, axis_xy), axis_xy)
            perp = diff - proj_on_axis
            return np.mean(np.linalg.norm(perp, axis=1))

        rad_pos = get_avg_radius(projs > 0)
        rad_neg = get_avg_radius(projs < 0)
        
        # Narrower end is the neck
        v_neck = axis_xy if rad_pos < rad_neg else -axis_xy
        
        # 2. Destination: upright on coaster
        dest_bottle = place_on(coaster_now, bottle)
        
        # 3. Pick the bottle
        held_bottle, why = pick_for(r, bottle, dest_bottle)
        if held_bottle is None:
            return s.fail(why)
        
        # 4. Reorient to vertical
        # Determine the tilt angle based on the neck's direction relative to the robot
        v_arm = np.array(held_bottle.where(r)[:2])
        v_arm /= np.linalg.norm(v_arm)
        
        # S > 0 means the neck points away from the base
        S = np.dot(v_neck, v_arm)
        
        # If neck is away (S > 0), pitching the wrist "towards base" (angle > 0) 
        # lifts the far end (the neck).
        tilt_angle = np.pi/2 if S > 0 else -np.pi/2
        
        # Reorient the bottle while it is lifted
        why = reorient(r, held_bottle, tilt_angle, pivot='grip')
        if why:
            return s.fail(why)
        
        # 5. Place the bottle upright.
        why = put(r, held_bottle, dest_bottle)
        if why:
            return s.fail(why)

    return None
