from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a hinged chest lid by its knob, put a cube inside, and close the lid.
    The chest is fixed to the table, front facing the arm.
    """
    # Constants
    LID_OPEN_DEG = 100  # Use slightly less than 110 to avoid hard end stop
    LID_OPEN_RAD = np.radians(LID_OPEN_DEG)
    
    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The cube is a block, but the chest itself might be seen as a block.
        # We look for the block that isn't the chest (usually the smaller one).
        blocks = sc.all('block')
        cube = None
        # The cube is 2.0-2.4 cm, the chest is ~8 cm wide.
        for b in blocks:
            if b.length < 0.05:
                cube = b
                break
        
        if cube is None:
            return s.fail('perception')

    # Use lid.center as the reference for the chest
    chest_center = lid.center
    
    # Lid geometry
    # radial(lid.center) is the unit vector from the arm's base to the lid's center.
    # Since the front faces the base, this vector points from front to back.
    u_depth = radial(lid.center)
    
    # D is the smaller dimension of the lid (the depth)
    D = min(lid.length, lid.width)
    knob = lid.knob
    
    # The knob is 1 cm from the front edge. 
    # The hinge is the back top edge of the chest.
    # Distance from knob to hinge (back edge) = D - 0.01
    R_knob = D - 0.01
    p_hinge_xy = knob.center + R_knob * u_depth
    z_hinge = knob.base_top # Top of the lid plate
    
    # Ball center height
    z_ball = knob.top - knob.radius
    
    def get_ball_pos(theta):
        """Calculate ball center position for lid angle theta (0 = shut)."""
        # xy: the ball moves in an arc from the knob.center (theta=0) to p_hinge_xy (theta=pi/2)
        xy = p_hinge_xy - np.cos(theta) * R_knob * u_depth
        # z: vertical component of the arc plus the height of the ball center above the plate
        z = z_hinge + np.sin(theta) * R_knob + (z_ball - z_hinge)
        return np.r_[xy, z]

    # 2. Open the Lid
    with step(r, 'open_lid') as s:
        p_start = get_ball_pos(0)
        # Grasp the ball knob from the sides (perpendicular to the depth axis)
        az_base = np.arctan2(u_depth[1], u_depth[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # Plan grasp for the ball knob
        plan = plan_grasp(r, p_start[:2], 2 * knob.radius, knob.top, 
                          z=z_ball, az=az_options, floor=z_hinge)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.02, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Swing the lid open along the arc
        for theta in np.linspace(0, LID_OPEN_RAD, 8):
            r.move_line(get_ball_pos(theta), held.R(), T=0.6)
            
        r.open(held.plan.gap_open)
        r.home()

    # 3. Put the Cube into the Chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Re-find the cube and the lid (to exclude)
        current_lid = sc.find('lid')
        current_cube = None
        for b in sc.all('block'):
            if b.length < 0.05:
                current_cube = b
                break
        
        if current_cube is None:
            return s.fail('perception')

        # Place the cube center in the chest, on the floor (roughly 6mm height)
        dest = place_at(chest_center, z=0.006, hover=0.15)
        
        # Pick the cube for the destination
        held, why = pick_for(r, current_cube, dest, at='mid')
        if held is None:
            return s.fail(why)
            
        # Use compliant=True to ensure it seats properly on the chest floor
        why = put(r, held, dest, compliant=True)
        if why:
            return s.fail(why)

    # 4. Close the Lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Target the knob at its current open position
        p_open = get_ball_pos(LID_OPEN_RAD)
        
        def closing_check(plan):
            """Verify the grasp can follow the closing arc without colliding/reaching limits."""
            q, worst = plan.q_at, 0.0
            for theta in np.linspace(LID_OPEN_RAD, 0, 10):
                p, R = plan.tcp_for(get_ball_pos(theta))
                q, off, turned = r.ik(p, R, q)
                worst = max(worst, off + 0.02 * turned)
            return worst < 0.006, 50 * worst

        az_base = np.arctan2(u_depth[1], u_depth[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # Search for a reachable grasp on the open knob that can complete the closing arc
        best_plan = None
        # Try slight variations in z for the grip if the first one fails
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
            
        # Close the lid along the arc
        for theta in np.linspace(LID_OPEN_RAD, 0, 8):
            r.move_line(get_ball_pos(theta), held.R(), T=0.6)
            
        r.open(held.plan.gap_open)
        r.home()

    return None

