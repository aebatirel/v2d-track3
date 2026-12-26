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
            # Sometimes identified as a block
            blocks = sc.all('block')
            for b in blocks:
                # The lid is flat and larger than the cube
                if b.top < 0.07 and b.length > 0.05:
                    lid = b
                    break
        if lid is None:
            return s.fail('perception')
        cube = sc.find('block', exclude=[lid])
        if cube is None:
            return s.fail('perception')

    # Lid geometry
    # Chest is front-facing, so depth direction is roughly radial from the arm's base
    u_depth = radial(lid.center)
    # The lid's width in the record for a 'lid' or 'block' is likely its depth
    lid_depth = lid.width if lid.width < lid.length else lid.length
    # Knob is 1cm from the front edge. Hinge is at the back edge.
    dist_knob_to_hinge = lid_depth - 0.01
    p_hinge = np.r_[lid.center + dist_knob_to_hinge * u_depth, lid.top]
    
    # Vector from hinge to knob when shut (theta=0)
    v_radius_shut = -dist_knob_to_hinge * np.r_[u_depth, 0]
    v_up = np.r_[0, 0, dist_knob_to_hinge]
    
    def get_knob_pos(theta):
        """Knob center position for lid angle theta (0=shut)."""
        return p_hinge + np.cos(theta) * v_radius_shut + np.sin(theta) * v_up

    # 2. Open the Lid
    with step(r, 'open_lid') as s:
        p_knob_start = get_knob_pos(0)
        # Grasp azimuth: perpendicular to the depth vector
        az_base = np.arctan2(u_depth[1], u_depth[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # Knob radius is roughly 8-9mm
        knob_r = 0.0085
        
        # Plan a grasp for the knob. We use a slightly higher z for the pads to ensure grip.
        plan = plan_grasp(r, p_knob_start[:2], 2 * knob_r, p_knob_start[2] + 0.01, 
                          z=p_knob_start[2], az=az_options, floor=lid.top)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Open the lid along the arc
        # The ball knob allows the hand to maintain its orientation while moving
        for theta in np.linspace(0, LID_OPEN_RAD, 8):
            r.move_line(get_knob_pos(theta), held.R(), T=0.8)
            
        r.open(held.plan.gap_open)
        r.home()

    # 3. Put the Cube into the Chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Find the chest: the largest part that isn't the cube or the open lid
        chest = sc.find('tray')
        if chest is None:
            # Fallback: find the largest block that isn't the cube
            all_blocks = sc.all('block')
            # Filter out the cube (small) and look for the chest (large)
            for b in all_blocks:
                if b.length > 0.05:
                    chest = b
                    break
        
        cube = sc.find('block', exclude=[chest])
        if cube is None or chest is None:
            return s.fail('perception')

        # Determine placing destination
        if chest.kind == 'tray':
            dest = place_in(chest, cube, floor=0.004)
        else:
            # If seen as a block, we target the center and set a reasonable hover
            dest = place_at(chest.center, z=0.004, hover=chest.top + 0.04)
            
        # Pick and put the cube
        held, why = pick_for(r, cube, dest, at='mid')
        if held is None:
            held, why = pick_for(r, cube, dest, at='top')
            if held is None:
                return s.fail(why)
            
        why = put(r, held, dest, compliant=True)
        if why:
            return s.fail(why)

    # 4. Close the Lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # The lid is now open and potentially seen as a block or board
        p_knob_open = get_knob_pos(LID_OPEN_RAD)
        # Find the part nearest to the expected open knob position
        open_lid = sc.find(near=p_knob_open, within=0.1)
        if open_lid is None:
            return s.fail('perception')
        
        # Grasp options for closing
        az_base = np.arctan2(u_depth[1], u_depth[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        knob_r = 0.0085
        
        # Try a few heights for the grasp to handle the open lid's tilt
        plan = None
        for z_off in [0.0, 0.01, -0.01]:
            p_try = p_knob_open + np.r_[0, 0, z_off]
            p_test = plan_grasp(r, p_try[:2], 2 * knob_r, p_try[2] + 0.01, 
                                z=p_try[2], az=az_options, floor=p_try[2] - 0.02)
            if p_test.ok:
                plan = p_test
                break
        
        if plan is None:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Close the lid along the arc back to 0
        for theta in np.linspace(LID_OPEN_RAD, 0, 8):
            r.move_line(get_knob_pos(theta), held.R(), T=0.8)
            
        r.open(held.plan.gap_open)
        r.home()

    return None
