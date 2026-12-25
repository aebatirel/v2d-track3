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
        
        # The coaster and cube often appear as a 'lid' (knob on plate).
        lid = sc.find('lid')
        coaster_disc = sc.find('disc')
        
        if lid:
            # If perceived as a lid, the 'lid' part includes the knob (cube).
            cube = lid
            coaster_center = lid.center
            coaster_top = lid.knob.base_top if hasattr(lid.knob, 'base_top') else 0.01
        elif coaster_disc:
            coaster_center = coaster_disc.center
            coaster_top = coaster_disc.top
            # Find a block (cube) that is either 'on' the coaster or very close to it.
            cube = sc.find('block', near=coaster_center, exclude=[coaster_disc])
            if cube is None:
                # Check if any part is explicitly stacked on the coaster.
                for p in sc.parts:
                    if p.on == coaster_disc:
                        cube = p
                        break
        else:
            # Fallback: the coaster might be seen as a round block.
            blocks = sc.all('block')
            coaster = None
            for b in blocks:
                if b.box and b.box.shape == 'round':
                    coaster = b
                    break
            
            if coaster:
                coaster_center = coaster.center
                coaster_top = coaster.top
                cube = sc.find('block', near=coaster_center, exclude=[coaster])
            else:
                # Last resort: guess coaster position from task description.
                coaster_center = np.r_[0.25, 0]
                coaster_top = 0.01
                cube = sc.find('block', near=coaster_center, within=0.1)

        if cube is None:
            s.note("cube not found, continuing to bottle")
        else:
            # Place the cube aside.
            cube_dest = place_aside(r, cube, dist=0.15)
            if cube_dest is None:
                return s.fail('unreachable')
            
            # Use at='mid' for a more stable grasp on the cube.
            held_cube, why = pick_for(r, cube, cube_dest, at='mid')
            if held_cube is None:
                return s.fail(why)
            
            why = put(r, held_cube, cube_dest)
            if why:
                return s.fail(why)

    # Phase 2: Stand the bottle on the coaster
    with step(r, 'place_bottle') as s:
        sc = see(r)
        
        # The bottle is the longest block on the table.
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception')
        # filter out any blocks that are on something else (like the cube if it's still there)
        table_blocks = [b for b in blocks if b.on is None]
        if not table_blocks: table_blocks = blocks
        bottle = max(table_blocks, key=lambda p: p.length if hasattr(p, 'length') and p.length else 0)
        
        # Redetect coaster center for higher precision.
        coaster_sc = sc.find('disc')
        if coaster_sc:
            target_xy = coaster_sc.center
            target_z = coaster_sc.top
        else:
            # Try to find a round block that looks like the coaster.
            round_blocks = [b for b in sc.all('block') if b.box and b.box.shape == 'round']
            if round_blocks:
                target_xy = round_blocks[0].center
                target_z = round_blocks[0].top
            else:
                target_xy = coaster_center
                target_z = coaster_top

        # Reachability Fix: Shift target_xy slightly towards the robot base to ensure the 
        # hand can reach the pose when the bottle is standing (since the coaster can be at 26cm).
        u_to_base = -target_xy / (np.linalg.norm(target_xy) + 1e-6)
        target_xy = target_xy + u_to_base * 0.005 # shift 5mm toward base

        # Goal: bottle foot at coaster center, standing upright.
        bottle_dest = place_at(target_xy, z=target_z, hover=0.08)
        
        # Pick the bottle mid-body.
        held_bottle, why = pick_for(r, bottle, bottle_dest, at='mid')
        if held_bottle is None:
            return s.fail(why)
        
        # Identify the neck direction.
        v_neck = find_neck_dir(bottle)
        
        # Determine orientation pitch. 
        # The robot's radial vector from base to the current TCP position.
        tcp_pos = held_bottle.where(r)
        u_radial = np.array(tcp_pos[:2])
        norm = np.linalg.norm(u_radial)
        u_radial = u_radial / norm if norm > 1e-3 else np.r_[1.0, 0.0]
        
        # Project neck vector onto radial vector.
        # If v_neck points away (dot > 0), we pitch by -pi/2 to bring it up.
        # If v_neck points toward (dot < 0), we pitch by pi/2.
        dot = v_neck @ u_radial
        angle = -np.pi / 2 if dot > 0 else np.pi / 2
        
        # Pitch the bottle to stand it up.
        why = reorient(r, held_bottle, angle, pivot='grip', keep_above=0.02)
        if why:
            return s.fail(why)
            
        # Put the bottle down on the coaster.
        why = put(r, held_bottle, bottle_dest)
        if why:
            return s.fail(why)

    return None
