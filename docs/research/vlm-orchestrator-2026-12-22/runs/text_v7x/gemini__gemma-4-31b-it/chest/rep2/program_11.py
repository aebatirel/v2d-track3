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
            # Fallback if not detected as lid
            blocks = sc.all('block')
            for b in blocks:
                if b.top < 0.1 and b.length > 0.05:
                    lid = b
                    break
            if lid is None:
                return s.fail('perception')
        
        cube = sc.find('block', exclude=[lid])
        if cube is None:
            return s.fail('perception')

    # Lid geometry derived from lid.knob
    knob = lid.knob
    u_depth = radial(knob.center) # Direction from base to knob (approx front-to-back)
    
    # Lid depth D is the smaller dimension of the lid
    D = min(lid.length, lid.width)
    
    # Ball center of the knob
    z_ball = knob.top - knob.radius
    z_hinge = knob.base_top
    
    # Hinge position: back edge of the lid plate
    # Knob is 1cm from front edge, so it's (D - 0.01)m from the back hinge
    p_hinge = np.r_[knob.center + (D - 0.01) * u_depth, z_hinge]
    R_knob = D - 0.01
    
    def get_ball_pos(theta):
        """Ball center position for lid angle theta (0=shut)."""
        # Rotation in the plane of u_depth and Z
        # v_shut is vector from hinge to ball when theta=0
        v_shut_xy = -R_knob * u_depth
        v_up_xy = np.r_[0, 0] 
        # Ball center z is z_hinge + R_knob*sin(theta) + (z_ball - z_hinge)
        xy = p_hinge[:2] + np.cos(theta) * v_shut_xy + np.sin(theta) * v_up_xy
        z = z_hinge + np.sin(theta) * R_knob + (z_ball - z_hinge)
        return np.r_[xy, z]

    # 2. Open the Lid
    with step(r, 'open_lid') as s:
        p_start = get_ball_pos(0)
        # Grasp the ball knob from the sides (perpendicular to u_depth)
        az_base = np.arctan2(u_depth[1], u_depth[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # plan_grasp for the ball. Width is 2*radius.
        # Use a slight z-offset to ensure the gripper captures the center
        plan = plan_grasp(r, p_start[:2], 2 * knob.radius, knob.top, 
                          z=z_ball, az=az_options, floor=z_hinge)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.02, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Open along the arc. The ball allows the hand to maintain a constant R
        for theta in np.linspace(0, LID_OPEN_RAD, 8):
            r.move_line(get_ball_pos(theta), held.R(), T=0.7)
            
        r.open(held.plan.gap_open)
        r.home()

    # 3. Put the Cube into the Chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        chest = sc.find('tray')
        if chest is None:
            # Chest might be seen as a block if the lid is open
            blocks = sc.all('block', exclude=[cube])
            for b in blocks:
                if b.length > 0.05:
                    chest = b
                    break
        
        cube = sc.find('block', exclude=[chest])
        if cube is None or chest is None:
            return s.fail('perception')

        # Define destination. If it's a tray, use place_in.
        if chest.kind == 'tray':
            dest = place_in(chest, cube, floor=0.004)
        else:
            # Create a place for a block-based chest.
            # Target is chest center, height just above floor.
            dest = place_at(chest.center, z=0.004, hover=chest.top + 0.05)
            
        # Pick the cube for this destination
        held, why = pick_for(r, cube, dest, at='mid')
        if held is None:
            return s.fail(why)
            
        # Place it inside. compliant=True handles the fit into the chest.
        why = put(r, held, dest, compliant=True)
        if why:
            return s.fail(why)

    # 4. Close the Lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        p_open = get_ball_pos(LID_OPEN_RAD)
        # Find the lid (or knob) to get current state
        lid_open = sc.find(near=p_open, within=0.1)
        if lid_open is None:
            # try finding any lid
            lid_open = sc.find('lid')
            if lid_open is None:
                return s.fail('perception')
        
        # The closing motion is the reverse of the opening motion
        def closing_check(plan):
            q, worst = plan.q_at, 0.0
            for theta in np.linspace(LID_OPEN_RAD, 0, 10):
                p, R = plan.tcp_for(get_ball_pos(theta))
                q, off, turned = r.ik(p, R, q)
                worst = max(worst, off + 0.02 * turned)
            return worst < 0.005, 50 * worst

        az_base = np.arctan2(u_depth[1], u_depth[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # Try to find a reachable grasp on the open lid
        best_plan = None
        for z_off in [0.0, 0.01, -0.01]:
            p_try = p_open + np.r_[0, 0, z_off]
            plan = plan_grasp(r, p_try[:2], 2 * knob.radius, p_try[2] + 0.01, 
                              z=p_try[2], az=az_options, floor=p_try[2] - 0.02, 
                              check=closing_check)
            if plan.ok:
                best_plan = plan
                break
        
        if best_plan is None:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: best_plan, retries=1, lift=0.02, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Close along the arc
        for theta in np.linspace(LID_OPEN_RAD, 0, 8):
            r.move_line(get_ball_pos(theta), held.R(), T=0.7)
            
        r.open(held.plan.gap_open)
        r.home()

    return None
