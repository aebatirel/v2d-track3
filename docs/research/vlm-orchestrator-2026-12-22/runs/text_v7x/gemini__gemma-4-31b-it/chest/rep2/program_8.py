from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a hinged chest lid by its knob, put a cube inside, and close the lid.
    The chest is fixed to the table, front facing the arm.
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
        cube = sc.find('block')
        if cube is None:
            return s.fail('perception')

    # Determine Lid/Chest Geometry
    # lid.center is the knob's center.
    # lid.width is the depth (shorter dimension of the plate).
    # lid.normal is the unit vector across the long side (depth direction).
    depth_vec = lid.normal
    if np.dot(depth_vec, lid.center) < 0:
        depth_vec = -depth_vec
    
    # Distance from knob to hinge is approx (depth - 1cm).
    dist_knob_to_hinge = lid.width - 0.01
    hinge_xy = lid.center + dist_knob_to_hinge * depth_vec
    p_hinge = np.r_[hinge_xy, lid.top]
    
    # Vectors for the arc of the knob (theta=0 is shut)
    v_shut = -dist_knob_to_hinge * np.r_[depth_vec, 0]
    v_up = np.r_[0, 0, dist_knob_to_hinge]
    
    def get_knob_pos(theta):
        """Calculates knob center position for lid angle theta (0=shut)."""
        return p_hinge + np.cos(theta) * v_shut + np.sin(theta) * v_up

    # 2. Open the Lid
    with step(r, 'open_lid') as s:
        p_knob_start = get_knob_pos(0)
        # Grasp azimuth: perpendicular to the depth vector
        az_base = np.arctan2(depth_vec[1], depth_vec[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        knob_r = lid.knob.radius if lid.knob else 0.008
        
        # Use a simpler plan_grasp for the knob
        plan = plan_grasp(r, p_knob_start[:2], 2 * knob_r, lid.knob.top, 
                          z=p_knob_start[2], az=az_options, floor=lid.top)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Open the lid along the arc
        for theta in np.linspace(0, LID_OPEN_RAD, 7):
            r.move_line(get_knob_pos(theta), held.R(), T=1.0)
            
        r.open(held.plan.gap_open)
        r.home()

    # 3. Put the Cube into the Chest
    with step(r, 'find_cube_and_chest') as s:
        sc = see(r)
        # The chest is now visible as a tray or a block (since lid is open).
        chest = sc.find('tray')
        if chest is None:
            # Find the block that isn't the cube
            blocks = sc.all('block')
            for b in blocks:
                if b.length > 0.05: # Chest is significantly larger than the cube
                    chest = b
                    break
        
        # Find the cube (the block that is NOT the chest)
        cube = sc.find('block', exclude=[chest])
        if cube is None or chest is None:
            return s.fail('perception')

    with step(r, 'place_cube') as s:
        # Use place_in for containers (trays)
        if chest.kind == 'tray':
            dest = place_in(chest, cube, floor=0.004)
        else:
            # If seen as a block, approximate a place_in by specifying floor
            dest = place_at(chest.center, z=0.004, hover=chest.top + 0.02)
            
        # Attempt to pick the cube for the destination
        held, why = pick_for(r, cube, dest, at='mid')
        if held is None:
            # Retry with a higher grasp if mid is unreachable
            held, why = pick_for(r, cube, dest, at='top')
            if held is None:
                return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # 4. Close the Lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # The open lid is now a separate part. Look for the part that is not the chest or cube.
        # It might be a 'lid' or 'block' or 'board'.
        open_lid = sc.find('lid')
        if open_lid is None:
            # Find the part nearest to the open knob position
            p_knob_open = get_knob_pos(LID_OPEN_RAD)
            open_lid = sc.find(near=p_knob_open, within=0.1, exclude=[chest, sc.find('block', exclude=[chest])])
            if open_lid is None:
                return s.fail('perception')
            
        p_knob_open = get_knob_pos(LID_OPEN_RAD)
        az_base = np.arctan2(depth_vec[1], depth_vec[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # Adjust grasp height for the open lid's knob
        knob_r = open_lid.knob.radius if (open_lid.knob) else 0.008
        
        # Try different heights if the default is unreachable
        for z_off in [0.0, 0.01, -0.01]:
            plan = plan_grasp(r, p_knob_open[:2], 2 * knob_r, p_knob_open[2] + z_off, 
                              z=p_knob_open[2] + z_off, az=az_options, floor=p_knob_open[2] - 0.02)
            if plan.ok:
                break
        else:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Close the lid along the arc
        for theta in np.linspace(LID_OPEN_RAD, 0, 7):
            r.move_line(get_knob_pos(theta), held.R(), T=1.0)
            
        r.open(held.plan.gap_open)
        r.home()

    return None
