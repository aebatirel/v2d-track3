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
        
        # The stove is the largest low part, often seen as a 'tray' or 'block'
        stove = sc.find('tray')
        if stove is None:
            stove = sc.find('block')
        if stove is None:
            return s.fail('perception')
            
        # The pot is an open cylinder, seen as a 'cup'
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
            
        # Search for the burner and knob as separate parts. 
        # If see() merged them into the stove, we'll have to use heuristics or sc.all().
        burner = sc.find('disc', near=stove)
        if burner is None:
            # Fallback: look for any small disc near the stove
            discs = sc.all('disc')
            for d in discs:
                if np.linalg.norm(d.center - stove.center) < 0.15:
                    burner = d
                    break
        
        # The knob is a small block on the stove.
        # We look for blocks other than the stove.
        all_blocks = sc.all('block')
        other_blocks = [b for b in all_blocks if b.id != stove.id]
        knob = None
        if other_blocks:
            # The knob is smaller than the stove
            knob = min(other_blocks, key=lambda b: b.length * b.width)
        
        # The mark is a small dot (disc or block) near the knob
        mark = None
        if knob:
            mark = sc.find('disc', near=knob, exclude=[stove, knob, burner] if burner else [stove, knob])
            if mark is None:
                mark = sc.find('block', near=knob, exclude=[stove, knob, burner] if burner else [stove, knob])
        
        # Heuristics for missing parts based on stove geometry
        # Stove center: stove.center, long axis: stove.axis
        # Front edge faces the arm.
        if burner is None:
            # Burner center: 0.5-1.5 cm behind middle, 1.0-2.5 cm to one side
            # We can't use these as exact coordinates for put(), but we can't find it.
            # If the burner is missing, the task might be impossible unless it's seen as a 'disc'.
            return s.fail('perception')
        
        if knob is None or mark is None:
            # Try to find the knob/mark as any small part near the stove
            candidates = [p for p in sc.all() if p.id not in (stove.id, pot.id, burner.id)]
            if not candidates:
                return s.fail('perception')
            # The knob is usually the most prominent block/disc near the front
            if knob is None:
                knob = min(candidates, key=lambda p: np.linalg.norm(p.center - stove.center))
            if mark is None:
                # Mark is the smallest thing near the knob
                mark_candidates = [p for p in candidates if p.id != knob.id]
                if mark_candidates:
                    mark = min(mark_candidates, key=lambda p: np.linalg.norm(p.center - knob.center))
                else:
                    return s.fail('perception')
            
        s.note(pot=pot.id, burner=burner.id, knob=knob.id, mark=mark.id)

    # Step 2: Place the pot on the burner
    with step(r, 'place_pot') as s:
        # Place on the burner disc. 
        # Burner is 3mm tall, stove is ~15mm. 
        # The reference point of the pot is its bottom.
        # burner.top is the height of the disc surface.
        dest_pot = place_on(burner, pot, gap=0.001)
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)
    
    # Step 3: Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        # Identify pointer direction from knob points
        k_center = np.array(knob.center)
        m_center = np.array(mark.center)
        
        # The pointer nose is the part of the knob furthest from its center 
        # along the axis of the grip bar.
        knob_pts = knob.P
        if len(knob_pts) < 10:
            # Fallback if points are missing
            p_max = k_center + 0.02 * np.array(knob.box.u)
        else:
            p_max = max(knob_pts, key=lambda p: np.linalg.norm(p[:2] - k_center))
        
        pointer_vec = np.array(p_max[:2]) - k_center
        current_ptr_angle = math.atan2(pointer_vec[1], pointer_vec[0])
        target_ptr_angle = math.atan2(m_center[1] - k_center[1], m_center[0] - k_center[0])
        
        # Shortest rotation angle
        diff = target_ptr_angle - current_ptr_angle
        turn_angle = (diff + math.pi) % (2 * math.pi) - math.pi
        
        if abs(turn_angle) < 0.05:
            r.log('knob_already_set')
            return None

        # Grasp the knob's grip bar using the box info.
        # The bar is along knob.box.u.
        u = np.array(knob.box.u)
        # Grasp at the end of the bar for leverage.
        p_grasp = k_center + 0.5 * knob.box.length * u
        # The jaws close across the bar (perpendicular to u).
        grasp_az = math.atan2(u[1], u[0]) + math.pi / 2.0
        
        # Plan a top-down grasp. 
        # We use plan_grasp to get the pose, then execute.
        plan = plan_grasp(r, p_grasp, knob.box.width, knob.top, az=grasp_az)
        
        r.move_line(plan.p, plan.R, T=1.0)
        r.open(MAX_GRASP_WIDTH)
        r.move_line(plan.p, plan.R, T=0.5)
        r.open(0.0) 
        
        # Rotate the knob using r.follow.
        radius = np.linalg.norm(p_grasp - k_center)
        start_theta = math.atan2(p_grasp[1] - k_center[1], p_grasp[0] - k_center[0])
        
        def p_fn(u_val):
            theta = start_theta + u_val * turn_angle
            return k_center + radius * np.array([math.cos(theta), math.sin(theta)])
            
        def R_fn(u_val):
            theta = start_theta + u_val * turn_angle
            # Orientation stays tangent to the arc.
            return topdown_R(theta + math.pi / 2.0)
            
        r.follow(p_fn, R_fn, T=4.0)
        
        r.open(MAX_GRASP_WIDTH)
        r.home()

    return None

ACTION: TEST
