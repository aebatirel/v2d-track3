from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a hinged chest lid by its knob, put a cube inside, and close the lid.
    The chest is fixed to the table, front facing the arm.
    """
    # Constants
    LID_OPEN_DEG = 90  # Use 90 degrees for a safe and reachable open position
    LID_OPEN_RAD = np.radians(LID_OPEN_DEG)
    
    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Cube is the smaller block
        blocks = sc.all('block')
        cube = None
        for b in blocks:
            if b.length < 0.05:
                cube = b
                break
        
        if cube is None:
            return s.fail('perception')

    # Chest Geometry
    # lid.center is the knob center. u_depth is the front-to-back direction.
    u_depth = radial(lid.center)
    depth = min(lid.length, lid.width)
    # Knob is 1cm from front edge; hinge is at the back edge.
    # Distance from knob center to hinge is (total depth - 1cm).
    R_arc = depth - 0.01
    p_hinge_xy = lid.center + R_arc * u_depth
    
    knob = lid.knob
    z_hinge = knob.base_top
    z_ball = knob.top - knob.radius
    
    def get_ball_pos(theta):
        """Position of ball center for lid angle theta (0 = shut)."""
        xy = p_hinge_xy - np.cos(theta) * R_arc * u_depth
        z = z_hinge + np.sin(theta) * R_arc + (z_ball - z_hinge)
        return np.r_[xy, z]

    # 2. Open the Lid
    with step(r, 'open_lid') as s:
        p_start = get_ball_pos(0)
        # Grasp the ball from the sides (square to u_depth)
        az_base = np.arctan2(u_depth[1], u_depth[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # Grasp the ball at its center height
        plan = plan_grasp(r, p_start[:2], 2 * knob.radius, knob.top, 
                          z=z_ball, az=az_options, floor=z_hinge)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.02, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Swing the lid open slowly
        for theta in np.linspace(0, LID_OPEN_RAD, 6):
            r.move_line(get_ball_pos(theta), held.R(), T=0.6)
            
        r.open(held.plan.gap_open)
        r.home()

    # 3. Put the Cube into the Chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Find the cube again; identify it by ID to be safe
        current_cube = sc.get(cube.id)
        if current_cube is None:
            # Fallback: find the smallest block
            blocks = sc.all('block')
            current_cube = min(blocks, key=lambda b: b.length) if blocks else None
        
        if current_cube is None:
            return s.fail('perception')

        # The destination is the chest center (below the lid)
        # Use place_at with a low z. We ensure the arm is folded before picking.
        dest = place_at(lid.center, z=0.006, hover=0.12)
        
        # Pick for the destination to ensure the grasp is compatible with putting it inside
        held, why = pick_for(r, current_cube, dest, at='mid')
        if held is None:
            return s.fail(why)
            
        # Put it in with compliant descent to hit the floor
        why = put(r, held, dest, compliant=True)
        if why:
            return s.fail(why)

    # 4. Close the Lid
    with step(r, 'close_lid') as s:
        # The knob is now at the open position
        p_open = get_ball_pos(LID_OPEN_RAD)
        
        def closing_check(plan):
            """Check if the closing arc is reachable with this grasp."""
            q, worst = plan.q_at, 0.0
            for theta in np.linspace(LID_OPEN_RAD, 0, 8):
                p, R = plan.tcp_for(get_ball_pos(theta))
                q, off, turned = r.ik(p, R, q)
                worst = max(worst, off + 0.02 * turned)
            return worst < 0.008, 50 * worst

        az_base = np.arctan2(u_depth[1], u_depth[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # Try a few z heights for the grasp to find a reachable path back
        best_plan = None
        for z_offset in [0.0, 0.01, -0.01]:
            p_try = p_open + np.r_[0, 0, z_offset]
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
            
        # Swing the lid shut
        for theta in np.linspace(LID_OPEN_RAD, 0, 6):
            r.move_line(get_ball_pos(theta), held.R(), T=0.6)
            
        r.open(held.plan.gap_open)
        r.home()

    return None

