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
        
        cube = sc.find('block', exclude=[lid])
        if cube is None:
            return s.fail('perception')

    # Save the center of the chest (which is the center of the shut lid)
    chest_center = lid.center
    
    # Lid geometry derived from the detected lid and knob
    knob = lid.knob
    # The chest front faces the arm, so radial(lid.center) points roughly front-to-back
    u_depth = radial(lid.center)
    
    # D is the smaller dimension of the lid (the depth)
    D = min(lid.length, lid.width)
    
    # Ball center of the knob
    z_ball = knob.top - knob.radius
    z_hinge = knob.base_top
    
    # Hinge position: the back top edge of the chest
    # The knob is 1cm from the front edge, so the hinge is (D - 0.01)m from the knob
    R_knob = D - 0.01
    p_hinge = np.r_[knob.center + R_knob * u_depth, z_hinge]
    
    def get_ball_pos(theta):
        """Ball center position for lid angle theta (0 = shut, flat)."""
        # xy position moves along the arc in the u_depth direction
        xy = p_hinge - np.cos(theta) * R_knob * u_depth
        # z position is hinge height + vertical component of the arc + offset to ball center
        z = z_hinge + np.sin(theta) * R_knob + (z_ball - z_hinge)
        return np.r_[xy, z]

    # 2. Open the Lid
    with step(r, 'open_lid') as s:
        p_start = get_ball_pos(0)
        # Grasp the ball knob from the sides (perpendicular to u_depth)
        az_base = np.arctan2(u_depth[1], u_depth[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # Plan grasp for the ball
        plan = plan_grasp(r, p_start[:2], 2 * knob.radius, knob.top, 
                          z=z_ball, az=az_options, floor=z_hinge)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.02, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Swing the lid open along the arc
        for theta in np.linspace(0, LID_OPEN_RAD, 8):
            r.move_line(get_ball_pos(theta), held.R(), T=0.8)
            
        r.open(held.plan.gap_open)
        r.home()

    # 3. Put the Cube into the Chest
    with step(r, 'place_cube') as s:
        # Look again to find current positions
        sc = see(r)
        # Use a fixed destination based on initial lid center for robustness
        # We want the cube center to be inside the chest and below the rim
        dest = place_at(chest_center, z=0.006, hover=0.15)
        
        # Find the cube again (excluding the open lid parts)
        cube = sc.find('block', exclude=[sc.find('lid')])
        if cube is None:
            # Fallback: find any block that isn't too large to be the chest walls
            blocks = sc.all('block')
            for b in blocks:
                if b.length < 0.05:
                    cube = b
                    break
            if cube is None:
                return s.fail('perception')

        # Pick the cube for this destination
        held, why = pick_for(r, cube, dest, at='mid')
        if held is None:
            return s.fail(why)
            
        # Place it inside. compliant=True helps it slide into the bottom
        why = put(r, held, dest, compliant=True)
        if why:
            return s.fail(why)

    # 4. Close the Lid
    with step(r, 'close_lid') as s:
        # Look for the knob in its open position
        sc = see(r)
        p_open = get_ball_pos(LID_OPEN_RAD)
        
        # Find the lid part nearest the expected open knob position
        lid_open = sc.find(near=p_open, within=0.15)
        if lid_open is None:
            # If not found, we assume the knob is still at p_open
            p_grasp = p_open
        else:
            # If found, use its center for the grasp (if it's the knob)
            p_grasp = np.r_[lid_open.center, lid_open.top - 0.01]

        def closing_check(plan):
            """Ensure the grasp can follow the closing arc."""
            q, worst = plan.q_at, 0.0
            for theta in np.linspace(LID_OPEN_RAD, 0, 10):
                p, R = plan.tcp_for(get_ball_pos(theta))
                q, off, turned = r.ik(p, R, q)
                worst = max(worst, off + 0.02 * turned)
            return worst < 0.006, 50 * worst

        az_base = np.arctan2(u_depth[1], u_depth[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # Search for a reachable grasp on the open lid that can close it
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
            
        # Close the lid along the arc
        for theta in np.linspace(LID_OPEN_RAD, 0, 8):
            r.move_line(get_ball_pos(theta), held.R(), T=0.8)
            
        r.open(held.plan.gap_open)
        r.home()

    return None
