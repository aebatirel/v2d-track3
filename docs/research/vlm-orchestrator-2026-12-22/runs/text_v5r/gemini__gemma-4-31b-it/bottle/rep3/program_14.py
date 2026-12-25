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
        
        # The coaster+cube often looks like a 'lid'.
        lid = sc.find('lid')
        coaster = sc.find('disc')
        
        if lid:
            # The lid is the perceived combination of coaster and cube.
            # pick_for(r, lid, ...) will target the knob (the cube).
            cube = lid
            coaster_center = lid.center
            coaster_top = lid.knob.base_top if hasattr(lid.knob, 'base_top') else 0.01
        elif coaster:
            # Coaster is seen as a disc, and the cube is a separate block.
            cube = sc.find('block', near=coaster, exclude=[coaster])
            if cube is None:
                # Maybe the cube is so small it's not seen, or misclassified.
                # We'll try to proceed, but the cube must be off the coaster.
                # Try to find any block near the coaster.
                cube = sc.find('block', near=coaster)
            
            coaster_center = coaster.center
            coaster_top = coaster.top
        else:
            # Fallback: search in the general coaster area
            coaster_center = np.r_[0.25, 0]
            coaster_top = 0.01
            cube = sc.find('block', near=coaster_center, within=0.1)
            if cube is None:
                return s.fail('perception')

        if cube is None:
            # If we still haven't found a cube but have a coaster,
            # the cube might already be off or invisible.
            s.note("cube not found, proceeding to bottle")
        else:
            # Place the cube aside.
            cube_dest = place_aside(r, cube, dist=0.15)
            if cube_dest is None:
                return s.fail('unreachable')
            
            # Use at='mid' to ensure a stable grasp on the cube.
            held_cube, why = pick_for(r, cube, cube_dest, at='mid')
            if held_cube is None:
                # If pick_for fails, we might be trying to lift the fixed coaster.
                # If the part was a lid, try picking just the knob (if possible) or fail.
                return s.fail(why)
            
            why = put(r, held_cube, cube_dest)
            if why:
                return s.fail(why)

    # Phase 2: Stand the bottle on the coaster
    with step(r, 'place_bottle') as s:
        sc = see(r)
        
        # The bottle is the longest block.
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception')
        bottle = max(blocks, key=lambda p: p.length if hasattr(p, 'length') and p.length else 0)
        
        # Redetect coaster center for precision.
        coaster_sc = sc.find('disc')
        if coaster_sc:
            target_xy = coaster_sc.center
            target_z = coaster_sc.top
        else:
            target_xy = coaster_center
            target_z = coaster_top

        # Goal: bottle foot at coaster center, standing upright.
        # Use a reasonable hover height to ensure reachability.
        bottle_dest = place_at(target_xy, z=target_z, hover=0.07)
        
        # Pick the bottle mid-body.
        held_bottle, why = pick_for(r, bottle, bottle_dest, at='mid')
        if held_bottle is None:
            return s.fail(why)
        
        # Identify the neck direction to ensure it stands neck up.
        v_neck = find_neck_dir(bottle)
        
        # The robot's radial vector from base to current TCP.
        tcp_pos = held_bottle.where(r)
        u_radial = np.array(tcp_pos[:2])
        norm = np.linalg.norm(u_radial)
        u_radial = u_radial / norm if norm > 1e-3 else np.r_[1.0, 0.0]
        
        # Project neck vector onto radial vector.
        # If v_neck points away (dot > 0), we need a negative pitch to move the neck up.
        # If v_neck points towards (dot < 0), we need a positive pitch.
        dot = v_neck @ u_radial
        angle = -np.pi / 2 if dot > 0 else np.pi / 2
        
        # Pitch the bottle to stand it up.
        # pivot='grip' rotates it around the TCP.
        why = reorient(r, held_bottle, angle, pivot='grip', keep_above=0.02)
        if why:
            return s.fail(why)
            
        # Put the bottle down on the coaster.
        why = put(r, held_bottle, bottle_dest)
        if why:
            return s.fail(why)

    return None
