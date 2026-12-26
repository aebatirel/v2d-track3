from lib7x import *
import numpy as np

def move_lid(r, knob_part, d, dist):
    """
    Grasp the knob of the lid and slide it in direction d for distance dist.
    Uses a simple path check to ensure the grasp is reachable throughout the slide.
    """
    # The knob is on top, so we grasp it with a top-down grasp.
    # We want to make sure the arm can follow the sliding path.
    def whole_way(plan):
        q, worst = plan.q_at, 0.0
        for u in np.linspace(0, 1, 10):
            # Target point for the reference point (knob center at the current slide position)
            p_target = np.r_[knob_part.center + d * dist * u, knob_part.top]
            p, R = plan.tcp_for(p_target)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    # Plan a grasp centered on the knob.
    # width = knob diameter. z is the middle of the pads.
    plan = plan_grasp(r, knob_part.center, knob_part.radius * 2, knob_part.top, 
                      z=knob_part.top - 0.01, floor=knob_part.top, check=whole_way)
    
    if not plan.ok:
        return 'unreachable'

    # Pick the knob. lift=0.01 to clear the lid slightly.
    held, why = pick(r, lambda attempt: plan, retries=1, lift=0.01)
    if held is None:
        return why

    # Execute the slide in small increments to detect end-stops (resistance).
    p0, R = r.tcp(), held.R()
    moved = 0.0
    step_size = 0.005
    direction_vec = np.r_[d, 0.0]
    
    # Move along the distance sign
    for x in np.arange(step_size, abs(dist) + step_size, step_size) * np.sign(dist):
        r.move_line(p0 + direction_vec * x, R, 0.3)
        # Check if the actual TCP has lagged behind the target TCP (resistance)
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.007:
            moved = float((r.tcp_measured() - p0) @ direction_vec)
            break
        moved = x
    
    # Release the knob carefully.
    r.relax(R)
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved

def run(r, sk, **options):
    # Initial perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        box = sc.find('block') # The box is the largest block
        pedestal = sc.find('block', exclude=[box])
        
        # The lid is either a 'lid' or a 'block' with a 'knob' part on it.
        lid = sc.find('lid')
        knob = sc.find('knob')
        
        if box is None or pedestal is None or knob is None:
            return s.fail('perception')
        
        # Identify the sliding direction d.
        # The lid slides out over the end that the knob is near.
        # Box axis is the long side.
        axis = box.axis
        # Direction from box center to knob projected on the axis.
        d_open = axis * np.sign((knob.center - box.center) @ axis)

    # Phase 1: Slide the lid open
    with step(r, 'open_lid') as s:
        # Lid slides out roughly 8cm.
        res = move_lid(r, knob, d_open, 0.09)
        if isinstance(res, str):
            return s.fail(res)
        s.note(moved=res)

    # Phase 2: Fetch the block
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # Find the block inside the box.
        # It should be a small block, distinct from the box and pedestal.
        block = sc.find('block', exclude=[box, pedestal])
        if block is None:
            return s.fail('perception')
        
        # Destination is on top of the pedestal.
        dest = place_on(pedestal, block)
        
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    # Phase 3: Slide the lid closed
    with step(r, 'close_lid') as s:
        # Refresh perception to find the knob again.
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
            
        # Slide in the opposite direction.
        res = move_lid(r, knob, -d_open, 0.09)
        if isinstance(res, str):
            return s.fail(res)
        s.note(moved=res)

    return None

