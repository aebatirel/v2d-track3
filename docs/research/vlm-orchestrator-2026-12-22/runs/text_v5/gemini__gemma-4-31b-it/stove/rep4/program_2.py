from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Place a pot on a stove burner and turn the knob to a red mark.
    """
    
    # Step 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The stove is the largest block on the table
        stove = sc.find('block')
        if stove is None:
            return s.fail('perception')
            
        # The burner is a disc on the stove
        burner = sc.find('disc', near=stove)
        if burner is None:
            burner = sc.find('disc')
            if burner is None:
                return s.fail('perception')

        # The knob is a block on the stove. 
        # It's a smaller block than the stove itself.
        all_blocks = sc.all('block')
        other_blocks = [b for b in all_blocks if b.id != stove.id]
        if not other_blocks:
            return s.fail('perception')
        
        # The knob is usually the smallest block on the stove
        knob = min(other_blocks, key=lambda b: b.length * b.width)
        
        # The mark is a small red dot, likely seen as a disc or block near the knob
        mark = sc.find('disc', near=knob, exclude=[stove, knob])
        if mark is None:
            mark = sc.find('block', near=knob, exclude=[stove, knob])
        if mark is None:
            # Last resort: find the smallest part near the knob that isn't the stove or knob
            candidates = [p for p in sc.all() if p.id not in (stove.id, knob.id, burner.id)]
            if not candidates:
                return s.fail('perception')
            mark = min(candidates, key=lambda p: np.linalg.norm(p.center - knob.center))
            
        # The pot is an open cylinder, seen as a 'cup'
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
            
        s.note(pot=pot.id, burner=burner.id, knob=knob.id, mark=mark.id)

    # Step 2: Place the pot on the burner
    with step(r, 'place_pot') as s:
        # place_on handles centering on the disc's center
        dest_pot = place_on(burner, pot)
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)
    
    # Step 3: Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        k_center = np.array(knob.center)
        m_center = np.array(mark.center)
        
        # The pointer is the white nose. We find it by looking for the 
        # point in the knob's cloud furthest from its center.
        knob_pts = knob.P
        p_max = max(knob_pts, key=lambda p: np.linalg.norm(p[:2] - k_center))
        pointer_vec = np.array(p_max[:2]) - k_center
        
        current_ptr_angle = math.atan2(pointer_vec[1], pointer_vec[0])
        target_ptr_angle = math.atan2(m_center[1] - k_center[1], m_center[0] - k_center[0])
        
        # Shortest rotation angle
        diff = target_ptr_angle - current_ptr_angle
        turn_angle = (diff + math.pi) % (2 * math.pi) - math.pi
        
        if abs(turn_angle) < 0.05: # Already essentially aligned
            r.log('knob_already_set')
            return None

        # Grasp the knob's grip bar. 
        # The bar is along knob.box.u.
        u = np.array(knob.box.u)
        # We grasp at the end of the bar to get maximum leverage.
        # To avoid blocking the mark, we could choose the end opposite the pointer,
        # but for simplicity we use a fixed offset.
        p_grasp = k_center + 0.5 * knob.box.length * u
        
        # The jaws must close across the bar (perpendicular to u).
        # az in plan_grasp is the azimuth of the grasp axis (line between pads).
        grasp_az = math.atan2(u[1], u[0]) + math.pi / 2.0
        
        # Plan a top-down grasp for the grip bar
        plan = plan_grasp(r, p_grasp, knob.box.width, knob.top, az=grasp_az)
        
        # 1. Move to approach position
        r.move_line(plan.p, plan.R, T=1.0)
        # 2. Ensure jaws are open
        r.open(MAX_GRASP_WIDTH)
        # 3. Move to exact grasp pose and close
        r.move_line(plan.p, plan.R, T=0.5)
        r.open(0.0) # Close the gripper
        
        # Define the arc for rotation using r.follow
        # The distance from the center to the grasp point
        radius = np.linalg.norm(p_grasp - k_center)
        start_theta = math.atan2(p_grasp[1] - k_center[1], p_grasp[0] - k_center[0])
        
        def p_fn(u_val):
            theta = start_theta + u_val * turn_angle
            return k_center + radius * np.array([math.cos(theta), math.sin(theta)])
            
        def R_fn(u_val):
            theta = start_theta + u_val * turn_angle
            # Orientation stays tangent to the arc
            return topdown_R(theta + math.pi / 2.0)
            
        # Execute the rotation
        r.follow(p_fn, R_fn, T=3.0)
        
        # Release and home
        r.open(MAX_GRASP_WIDTH)
        r.home()

    return None

