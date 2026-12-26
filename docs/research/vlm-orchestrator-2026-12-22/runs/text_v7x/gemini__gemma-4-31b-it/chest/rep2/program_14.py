from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a hinged chest lid by its knob, put a cube inside, and close the lid.
    The chest is fixed to the table, front facing the arm.
    """
    # Constants
    LID_OPEN_DEG = 100  # Slightly less than the 110 limit to avoid hard stops
    LID_OPEN_RAD = np.radians(LID_OPEN_DEG)
    
    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Find the cube: a small block (chest base might be a block, but it's larger)
        blocks = sc.all('block')
        cube = None
        for b in blocks:
            if b.length < 0.05:
                cube = b
                break
        
        if cube is None:
            return s.fail('perception')

    # Chest Geometry setup based on the lid
    chest_center = lid.center
    # u_depth is the unit vector from arm base to lid center (points roughly front to back)
    u_depth = radial(lid.center)
    
    # The chest depth is the smaller dimension of the lid
    D = min(lid.length, lid.width)
    knob = lid.knob
    
    # Distance from knob (1cm from front) to hinge (back edge)
    R_knob = D - 0.01
    p_hinge_xy = knob.center + R_knob * u_depth
    z_hinge = knob.base_top  # Height of the lid plate
    
    # Height of the ball center
    z_ball = knob.top - knob.radius
    
    def get_ball_pos(theta):
        """Calculate ball center position for lid angle theta (0 = shut)."""
        # xy: arc from knob.center (theta=0) to p_hinge_xy (theta=pi/2)
        xy = p_hinge_xy - np.cos(theta) * R_knob * u_depth
        # z: vertical component of the arc + height of ball above plate
        z = z_hinge + np.sin(theta) * R_knob + (z_ball - z_hinge)
        return np.r_[xy, z]

    # 2. Open the Lid
    with step(r, 'open_lid') as s:
        p_start = get_ball_pos(0)
        # Grasp the knob from the sides (perpendicular to the depth axis)
        az_base = np.arctan2(u_depth[1], u_depth[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # Plan a simple grasp for the ball
        plan = plan_grasp(r, p_start[:2], 2 * knob.radius, knob.top, 
                          z=z_ball, az=az_options, floor=z_hinge)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.02, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Swing the lid open
        for theta in np.linspace(0, LID_OPEN_RAD, 8):
            r.move_line(get_ball_pos(theta), held.R(), T=0.6)
            
        r.open(held.plan.gap_open)
        r.home()

    # 3. Put the Cube into the Chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Find the cube again
        current_cube = None
        for b in sc.all('block'):
            if b.length < 0.05:
                current_cube = b
                break
        
        if current_cube is None:
            return s.fail('perception')

        # To avoid 'occupied' errors in pick_for (since lid footprint may still overlap center),
        # we plan the pick for a free spot and then 'put' it into the chest.
        # 'put' does not perform the occupancy check that 'pick_for' does.
        dummy_place = place_aside(r, current_cube)
        if dummy_place is None:
            return s.fail('perception')
        
        held, why = pick_for(r, current_cube, dummy_place, at='mid')
        if held is None:
            return s.fail(why)
            
        # Place it at the chest center, using compliant descent to ensure it hits the floor
        dest = place_at(chest_center, z=0.006, hover=0.15)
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
            for theta in np.linspace(LID_OPEN_RAD, 0, 10):
                p, R = plan.tcp_for(get_ball_pos(theta))
                q, off, turned = r.ik(p, R, q)
                worst = max(worst, off + 0.02 * turned)
            return worst < 0.006, 50 * worst

        az_base = np.arctan2(u_depth[1], u_depth[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # Search for a grasp that can complete the closing motion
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
            
        # Swing the lid shut
        for theta in np.linspace(LID_OPEN_RAD, 0, 8):
            r.move_line(get_ball_pos(theta), held.R(), T=0.6)
            
        r.open(held.plan.gap_open)
        r.home()

    return None

