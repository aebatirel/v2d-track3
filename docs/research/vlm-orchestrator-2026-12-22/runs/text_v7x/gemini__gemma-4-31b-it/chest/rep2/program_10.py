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
            blocks = sc.all('block')
            for b in blocks:
                if b.top < 0.07 and b.length > 0.05:
                    lid = b
                    break
        if lid is None:
            return s.fail('perception')
        
        cube = sc.find('block', exclude=[lid])
        if cube is None:
            return s.fail('perception')

    # Lid geometry calculations
    # The chest is front-facing, so depth is radial from the base
    u_depth = radial(lid.center)
    # Determine the depth of the lid (the smaller dimension of its rectangular top)
    lid_depth = lid.width if lid.width < lid.length else lid.length
    
    # Hinge is at the back edge. Lid center is the middle.
    p_hinge = np.r_[lid.center + (lid_depth / 2) * u_depth, lid.top]
    # Radius from hinge to the knob center
    dist_knob_to_hinge = lid_depth - 0.01 # Knob is 1cm from the front edge
    v_radius_shut = -dist_knob_to_hinge * np.r_[u_depth, 0]
    v_up = np.r_[0, 0, dist_knob_to_hinge]
    
    def get_knob_pos(theta):
        """Knob center position for lid angle theta (0=shut)."""
        return p_hinge + np.cos(theta) * v_radius_shut + np.sin(theta) * v_up

    # 2. Open the Lid
    with step(r, 'open_lid') as s:
        p_knob_start = get_knob_pos(0)
        # The knob is a ball, we can grasp it from the sides (perpendicular to depth)
        az_base = np.arctan2(u_depth[1], u_depth[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        knob_r = 0.0085
        
        # Plan a grasp for the knob. We use a slightly higher z for the pads to avoid the lid.
        plan = plan_grasp(r, p_knob_start[:2], 2 * knob_r, p_knob_start[2] + 0.01, 
                          z=p_knob_start[2], az=az_options, floor=lid.top)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.01, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Open the lid along the arc
        # The ball knob allows the gripper to maintain orientation while moving
        for theta in np.linspace(0, LID_OPEN_RAD, 8):
            r.move_line(get_knob_pos(theta), held.R(), T=0.8)
            
        r.open(held.plan.gap_open)
        r.home()

    # 3. Put the Cube into the Chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Find the chest (the tray) and the cube
        chest = sc.find('tray')
        if chest is None:
            all_blocks = sc.all('block')
            for b in all_blocks:
                if b.length > 0.05:
                    chest = b
                    break
        
        cube = sc.find('block', exclude=[chest])
        if cube is None or chest is None:
            return s.fail('perception')

        # Use place_in if it's a tray, else a custom place_at.
        if chest.kind == 'tray':
            dest = place_in(chest, cube, floor=0.004)
        else:
            dest = place_at(chest.center, z=0.004, hover=chest.top + 0.05)
            
        # PROBLEM: pick_for may fail because the open lid is seen as 'occupying' the target.
        # To bypass this, we use a direct pick without a destination check.
        # First, define a basic grasp for the cube.
        cube_az = np.arctan2(cube.center[1], cube.center[0])
        cube_grasp_az = [cube_az + np.pi/2, cube_az - np.pi/2]
        
        cube_plan = plan_grasp(r, cube.center, cube.width * 1.1, cube.top, 
                               z=cube.top / 2, az=cube_grasp_az, floor=0.0)
        
        if not cube_plan.ok:
            # Try pick_for if custom plan fails
            held, why = pick_for(r, cube, dest, at='mid')
            if held is None:
                return s.fail(why)
        else:
            held, why = pick(r, lambda attempt: cube_plan, retries=1)
            if held is None:
                # Final attempt with pick_for
                held, why = pick_for(r, cube, dest, at='mid')
                if held is None:
                    return s.fail(why)
            
        # Put the cube in the chest. compliant=True helps with fit.
        why = put(r, held, dest, compliant=True)
        if why:
            return s.fail(why)

    # 4. Close the Lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        p_knob_open = get_knob_pos(LID_OPEN_RAD)
        # Find the part nearest to the expected open knob position
        open_lid = sc.find(near=p_knob_open, within=0.1)
        if open_lid is None:
            return s.fail('perception')
        
        # Search for a grasp that works for the entire closing arc
        def closing_check(plan):
            q, worst = plan.q_at, 0.0
            for theta in np.linspace(LID_OPEN_RAD, 0, 10):
                p, R = plan.tcp_for(get_knob_pos(theta))
                q, off, turned = r.ik(p, R, q)
                worst = max(worst, off + 0.02 * turned)
            return worst < 0.005, 50 * worst

        az_base = np.arctan2(u_depth[1], u_depth[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        knob_r = 0.0085
        
        # Try a few z-offsets to find a reachable grasp on the tilted lid
        best_plan = None
        for z_off in [0.0, 0.01, -0.01]:
            p_try = p_knob_open + np.r_[0, 0, z_off]
            plan = plan_grasp(r, p_try[:2], 2 * knob_r, p_try[2] + 0.01, 
                              z=p_try[2], az=az_options, floor=p_try[2] - 0.02, 
                              check=closing_check)
            if plan.ok:
                best_plan = plan
                break
        
        if best_plan is None:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: best_plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Close the lid along the arc
        for theta in np.linspace(LID_OPEN_RAD, 0, 8):
            r.move_line(get_knob_pos(theta), held.R(), T=0.8)
            
        r.open(held.plan.gap_open)
        r.home()

    return None

