from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a hinged chest lid by its knob, put a cube inside, and close the lid.
    """
    # Constants
    LID_OPEN_DEG = 110
    LID_OPEN_RAD = np.radians(LID_OPEN_DEG)
    
    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        lid_id = lid.id
        cube = sc.find('block')
        if cube is None:
            # Cube might be obscured; we will look for it again after opening the lid
            cube = None

    # Determine Lid/Chest Geometry
    # The chest is fixed, front facing the arm.
    # lid.normal is the unit vector across the long side (width).
    # For the chest, this is the depth direction.
    depth_vec = lid.normal
    if np.dot(depth_vec, lid.center) < 0:
        depth_vec = -depth_vec
    
    # The knob is approx 1 cm from the front edge.
    # Distance from knob to hinge is approx lid.width - 0.01.
    dist_knob_to_hinge = lid.width - 0.01
    hinge_xy = lid.knob.center + dist_knob_to_hinge * depth_vec
    p_hinge = np.r_[hinge_xy, lid.top] # Use the plate top as hinge height
    
    # Vectors for the arc of the knob
    v_shut = -dist_knob_to_hinge * np.r_[depth_vec, 0]
    v_up = np.r_[0, 0, dist_knob_to_hinge]
    
    def get_knob_pos(theta):
        """Calculates knob center position for lid angle theta (0=shut)."""
        return p_hinge + np.cos(theta) * v_shut + np.sin(theta) * v_up

    # 2. Open the Lid
    with step(r, 'open_lid') as s:
        p_knob_start = get_knob_pos(0)
        # Grasp azimuth: square to the depth vector (across the knob)
        az_base = np.arctan2(depth_vec[1], depth_vec[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # Use the knob's actual radius from perception if available
        knob_r = lid.knob.radius if lid.knob else 0.008
        
        plan = plan_grasp(r, p_knob_start[:2], 2 * knob_r, lid.knob.top, 
                          z=p_knob_start[2], az=az_options, floor=lid.top)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Open the lid in segments to approximate the arc
        for theta in np.linspace(0, LID_OPEN_RAD, 6):
            r.move_line(get_knob_pos(theta), held.R(), T=1.0)
            
        r.open(held.plan.gap_open)
        r.home()

    # 3. Put the Cube into the Chest
    with step(r, 'find_cube_and_chest') as s:
        sc = see(r)
        # After opening, the original identity (id 1) often shifts to the chest base.
        chest = sc.get(lid_id)
        if chest is None or chest.kind not in ('tray', 'block', 'cup'):
            chest = sc.find('tray', near=lid.center)
            if chest is None:
                chest = sc.find('block', near=lid.center)
        
        # Find the cube (a block that is NOT the chest)
        cube = sc.find('block', exclude=[chest])
        if cube is None or chest is None:
            return s.fail('perception')

    with step(r, 'place_cube') as s:
        # Define the target destination inside the chest
        if chest.kind in ('tray', 'cup'):
            dest = place_in(chest, cube, floor=0.004)
        else:
            # If seen as a block, assume it's a box and use its center
            dest = place_at(chest.center, z=0.004)
            
        # Try picking the cube. Use 'mid' first, then 'top' if unreachable.
        held, why = pick_for(r, cube, dest, at='mid')
        if held is None:
            held, why = pick_for(r, cube, dest, at='top')
            if held is None:
                # If still unreachable, try a simpler place_at to reduce pick_for constraints
                alt_dest = place_at(chest.center, z=0.004)
                held, why = pick_for(r, cube, alt_dest, at='mid')
                if held is None:
                    return s.fail(why)
                dest = alt_dest
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # 4. Close the Lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # The open lid is now a separate part. Look for a part near the chest that is not the chest or cube.
        # It might still be recognized as a 'lid' or seen as a 'block'/'board'.
        open_lid = sc.find('lid')
        if open_lid is None:
            open_lid = sc.find('block', near=chest.center, exclude=[chest, sc.find('block', exclude=[chest])])
            if open_lid is None:
                # Fallback: the largest part remaining near the center
                parts = sc.all(near=chest.center, within=0.15, exclude=[chest])
                if parts:
                    open_lid = parts[0]

        if open_lid is None:
            return s.fail('perception')
            
        p_knob_open = get_knob_pos(LID_OPEN_RAD)
        az_base = np.arctan2(depth_vec[1], depth_vec[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # The open lid's knob height is now different. Use the calculated arc position.
        knob_r = open_lid.knob.radius if (open_lid.knob) else 0.008
        
        plan = plan_grasp(r, p_knob_open[:2], 2 * knob_r, p_knob_open[2] + 0.01, 
                          z=p_knob_open[2], az=az_options, floor=p_knob_open[2]-0.02)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Close the lid using the calculated arc
        for theta in np.linspace(LID_OPEN_RAD, 0, 6):
            r.move_line(get_knob_pos(theta), held.R(), T=1.0)
            
        r.open(held.plan.gap_open)
        r.home()

    return None

