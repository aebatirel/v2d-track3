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
        
        # The stove is the largest block
        stove = sc.find('block')
        if stove is None:
            return s.fail('perception')
            
        # The burner is a disc on the stove
        burner = sc.find('disc', near=stove)
        if burner is None:
            # Burner might be seen as a block if it's very thick, but it's 3mm.
            # Let's try searching for any disc first.
            burner = sc.find('disc')
            if burner is None:
                return s.fail('perception')

        # The knob is a block on the stove (smaller than stove)
        knobs = sc.all('block')
        # Exclude the stove itself from the list of blocks
        other_blocks = [b for b in knobs if b.id != stove.id]
        if not other_blocks:
            return s.fail('perception')
        # The knob is typically the smaller block near the front edge
        knob = min(other_blocks, key=lambda b: b.length * b.width)
        
        # The mark is a small red dot, likely seen as a small disc or block near the knob
        mark = sc.find('disc', near=knob, exclude=[stove, knob])
        if mark is None:
            mark = sc.find('block', near=knob, exclude=[stove, knob])
            
        if mark is None:
            # Fallback: search for any small part near the knob
            all_small = sc.all()
            candidates = [p for p in all_small if p.id not in (stove.id, knob.id, burner.id)]
            if not candidates:
                return s.fail('perception')
            mark = min(candidates, key=lambda p: np.linalg.norm(p.center - knob.center))
            
        # The pot is a cup (open cylinder)
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
            
        s.note(pot=pot.id, burner=burner.id, knob=knob.id, mark=mark.id)

    # Step 2: Place the pot on the burner
    with step(r, 'place_pot') as s:
        # place_on handles centering on the disc
        dest_pot = place_on(burner, pot)
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)
    
    # Step 3: Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        # The pointer is the part of the knob furthest from its center (the white nose)
        knob_pts = knob.P
        k_center = np.array(knob.center)
        # Find the point furthest from the center to identify the pointer direction
        p_max = max(knob_pts, key=lambda p: np.linalg.norm(p[:2] - k_center))
        pointer_vec = np.array(p_max[:2]) - k_center
        
        current_angle = math.atan2(pointer_vec[1], pointer_vec[0])
        target_angle = math.atan2(mark.center[1] - k_center[1], mark.center[0] - k_center[0])
        
        # Calculate the shortest rotation angle
        diff = target_angle - current_angle
        turn_angle = (diff + math.pi) % (2 * math.pi) - math.pi
        
        if abs(turn_angle) < 0.05: # Already close enough
            r.log('knob_already_set')
            return None

        # To turn the knob, we grasp the grip bar near the pointer.
        # The grip bar is the long axis of the knob's box.
        u = np.array(knob.box.u)
        # The pointer is at one end of the bar. Let's determine which end based on p_max.
        if np.dot(pointer_vec, u) > 0:
            grasp_center = k_center + (knob.box.length / 2.0) * u
        else:
            grasp_center = k_center - (knob.box.length / 2.0) * u
            
        # Plan a grasp for the grip bar: jaws perpendicular to the bar axis
        # Width of the grip bar is roughly the knob's box width.
        grasp_width = knob.box.width
        grasp_az = math.atan2(u[1], u[0]) + math.pi / 2.0
        
        # Using a custom pick sequence since it's a fixed part (no lift)
        plan = plan_grasp(r, grasp_center, grasp_width, knob.top, az=grasp_az)
        
        # Execute the grasp without lifting
        r.move_line(plan.p, plan.R, T=1.0)
        r.open(MAX_GRASP_WIDTH) # Ensure open before closing
        r.move_line(plan.p, plan.R, T=0.5)
        r.grab(plan)
        
        # Rotate the knob in an arc
        # TCP is currently at grasp_center. Radius of arc is distance from k_center.
        radius = np.linalg.norm(grasp_center - k_center)
        
        # Create a path for the turn
        steps = 10
        path_p = []
        path_R = []
        
        start_theta = math.atan2(grasp_center[1] - k_center[1], grasp_center[0] - k_center[0])
        for i in range(steps + 1):
            theta = start_theta + (turn_angle * i / steps)
            p = k_center + radius * np.array([math.cos(theta), math.sin(theta)])
            # Orientation stays tangent to the arc (jaws across the bar)
            R = topdown_R(theta + math.pi / 2.0)
            path_p.append(p)
            path_R.append(R)
            
        # Use r.follow to move along the arc
        # We wrap the path in a function as required by r.follow (or just use a sequence of move_line)
        # Given the API, a sequence of move_lines is safer for small turns.
        for i in range(steps):
            r.move_line(path_p[i+1], path_R[i+1], T=0.2)
            
        r.open(MAX_GRASP_WIDTH)
        r.home()

    return None
