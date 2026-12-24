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
        
        # The pot is an open cylinder, seen as a 'cup'
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
            
        # Burner is a black disc on the stove
        burner = sc.find('disc')
        if burner is None:
            return s.fail('perception')
            
        # Stove is a flat toy stove top. Usually the largest low part.
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if blocks:
                stove = max(blocks, key=lambda b: b.length * b.width)
        
        if stove is None:
            return s.fail('perception')
            
        # Identify the knob and mark among the remaining parts.
        # The knob is a small block with a grip bar.
        # The mark is a small red dot (disc or block).
        others = [p for p in sc.all() if p.id not in (pot.id, burner.id, stove.id)]
        if len(others) < 2:
            return s.fail('perception')
            
        # Knob is generally larger/more prominent than the mark.
        knob = max(others, key=lambda p: p.length * p.width if p.kind=='block' else 0.01)
        mark = min(others, key=lambda p: p.length * p.width if p.kind=='block' else 0.01)
        
        if knob is None or mark is None:
            return s.fail('perception')
            
        s.note(pot=pot.id, burner=burner.id, knob=knob.id, mark=mark.id)

    # Step 2: Place the pot on the burner
    with step(r, 'place_pot') as s:
        # Place the pot's bottom on the burner top.
        # burner.top is the height of the disc surface.
        dest_pot = place_on(burner, pot, gap=0.002)
        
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
        
        # Determine pointer direction. 
        # The pointer is at one end of the grip bar (knob.box.u).
        # It starts within 25 deg of OFF (pointing towards the robot/front edge).
        u = np.array(knob.box.u)
        v_to_base = -k_center / np.linalg.norm(k_center)
        
        if np.dot(u, v_to_base) > 0:
            pointer_vec = u
        else:
            pointer_vec = -u
            
        # Target angle is the vector from knob to mark.
        target_vec = m_center - k_center
        target_vec /= np.linalg.norm(target_vec)
        
        # Compute rotation angle.
        curr_angle = math.atan2(pointer_vec[1], pointer_vec[0])
        targ_angle = math.atan2(target_vec[1], target_vec[0])
        turn_angle = wrap(targ_angle - curr_angle)
        
        if abs(turn_angle) < 0.05:
            r.log('knob_already_set')
            return None

        # Grasp the knob by the bar.
        # Grasp center: slightly offset from center along the bar.
        grasp_center = k_center + 0.015 * pointer_vec
        # Azimuth: the jaws close perpendicular to the bar's axis.
        grasp_az = math.atan2(u[1], u[0]) + math.pi / 2.0
        
        plan = plan_grasp(r, grasp_center, knob.box.width, knob.top, az=grasp_az)
        
        # Use low-level grab to execute the grasp.
        grab_ok, why_grab = grab(r, plan)
        if not grab_ok:
            return s.fail(why_grab)
        
        # Execute rotation.
        radius = np.linalg.norm(grasp_center - k_center)
        start_theta = math.atan2(grasp_center[1] - k_center[1], grasp_center[0] - k_center[0])
        
        def p_fn(u_val):
            theta = start_theta + u_val * turn_angle
            return k_center + radius * np.array([math.cos(theta), math.sin(theta)])
            
        def R_fn(u_val):
            theta = start_theta + u_val * turn_angle
            # Hand remains tangent to the arc.
            return topdown_R(theta + math.pi / 2.0)
            
        r.follow(p_fn, R_fn, T=3.0)
        
        # Release and clean up.
        r.open(0.05)
        r.home()

    return None

