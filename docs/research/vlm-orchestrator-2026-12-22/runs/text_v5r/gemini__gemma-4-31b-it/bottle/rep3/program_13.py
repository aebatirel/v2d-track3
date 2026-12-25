from lib5 import *
import numpy as np

def find_neck_dir(part):
    """
    Finds the unit vector along the bottle's axis pointing toward the neck.
    The bottle is seen as a 'block' with a long axis.
    """
    if part.kind != 'block' or not hasattr(part, 'axis'):
        return np.r_[1.0, 0.0]
        
    axis = np.array(part.axis)
    # Center points around the part's center
    pts = part.P[:, :2] - np.array(part.center)
    # Project points onto the axis to split them into two halves
    proj = pts @ axis
    
    half1 = pts[proj > 0]
    half2 = pts[proj < 0]
    
    def get_avg_radius(p):
        if len(p) == 0: return 1e6
        # Distance from point to axis in 2D: |p x axis|
        dist = np.abs(np.cross(p, axis))
        return np.mean(dist)
    
    # The neck is narrower than the body
    if get_avg_radius(half1) < get_avg_radius(half2):
        return axis
    else:
        return -axis

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster and stand a bottle upright (neck up) on the coaster.
    """
    
    # Phase 1: Perception and clearing the cube
    with step(r, 'clear_cube') as s:
        sc = see(r)
        # The coaster is a round disc.
        coaster = sc.find('disc')
        if coaster is None:
            # Fallback: find a round block in the expected coaster area.
            coaster = sc.find('block', near=np.r_[0.25, 0], within=0.1)
            if coaster is None:
                return s.fail('perception')
        
        # The cube is the block nearest the coaster.
        cube = sc.find('block', near=coaster, exclude=[coaster])
        if cube is None:
            # If we can't find a separate block, maybe it's seen as a lid (cube = knob).
            lid = sc.find('lid')
            if lid:
                # In this case, treat the lid as the object to move (the knob is the cube).
                cube = lid
            else:
                return s.fail('perception')
        
        # Place the cube aside.
        cube_dest = place_aside(r, cube, dist=0.15)
        if cube_dest is None:
            return s.fail('unreachable')
        
        # If cube is a 'lid', pick_for automatically targets the knob (the cube).
        held_cube, why = pick_for(r, cube, cube_dest, at='mid')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, cube_dest)
        if why:
            return s.fail(why)

    # Phase 2: Stand the bottle on the coaster
    with step(r, 'place_bottle') as s:
        # Refresh scene to find bottle and coaster.
        sc = see(r)
        # The bottle is the longest block.
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception')
        bottle = max(blocks, key=lambda p: p.length if hasattr(p, 'length') and p.length else 0)
        
        # The coaster should be a disc now that the cube is gone.
        coaster = sc.find('disc')
        if coaster is None:
            # Re-use the previous coaster center if not found.
            # Since we don't have the previous 'coaster' object here, we search again.
            coaster = sc.find('block', near=np.r_[0.25, 0], within=0.1)
            if coaster is None:
                return s.fail('perception')

        # Goal: bottle foot at coaster center, standing upright.
        # Lower hover height to improve reachability (previous failures were at 0.15m).
        bottle_dest = place_at(coaster.center, z=coaster.top, hover=0.06)
        
        # Pick the bottle mid-body.
        held_bottle, why = pick_for(r, bottle, bottle_dest, at='mid')
        if held_bottle is None:
            return s.fail(why)
        
        # Identify the neck direction to ensure it stands neck up.
        v_neck = find_neck_dir(bottle)
        
        # The robot's vertical plane is defined by the radial vector from base to TCP.
        u_radial = np.array(held_bottle.where(r)[:2])
        norm = np.linalg.norm(u_radial)
        u_radial = u_radial / norm if norm > 1e-3 else np.r_[1.0, 0.0]
        
        # Dot product determines if neck points away or towards the base.
        dot = v_neck @ u_radial
        
        # To stand the bottle neck up:
        # If neck is away from base (dot > 0), a pitch of pi/2 (TCP points away) 
        # will align the neck with the Z axis.
        # If neck is towards base (dot < 0), a pitch of -pi/2 will align it with Z.
        angle = np.pi / 2 if dot > 0 else -np.pi / 2
        
        # Use pivot='grip' for a simple pitch of the whole bottle.
        # keep_above=0.02 ensures the bottle doesn't hit the table during rotation.
        why = reorient(r, held_bottle, angle, pivot='grip', keep_above=0.02)
        if why:
            return s.fail(why)
            
        why = put(r, held_bottle, bottle_dest)
        if why:
            return s.fail(why)

    return None

