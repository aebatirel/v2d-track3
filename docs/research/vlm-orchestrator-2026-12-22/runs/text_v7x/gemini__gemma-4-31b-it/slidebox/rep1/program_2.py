from lib7x import *
import numpy as np

def move_lid(r, knob, d, dist):
    """
    Grasp the knob of the lid and slide it in direction d for distance dist.
    dist > 0 to open, dist < 0 to close.
    """
    # Using a slightly lower grasp to improve reachability for the close motion.
    # Knob height is 16-20mm. Grip at 10mm above the lid.
    z_grip = knob.top - 0.01 
    floor = knob.top - 0.02 # Approximate lid height
    
    def whole_way(plan):
        q, worst = plan.q_at, 0.0
        # Check reachability along the sliding path
        for u in np.linspace(0, 1, 10):
            # Target reference point: knob center moves by d*dist*u
            p_ref = np.r_[knob.center + d * dist * u, floor]
            p, R = plan.tcp_for(p_ref)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    # Knob is round, so az can be arbitrary. Let's use the default grasp.
    plan = plan_grasp(r, knob.center, knob.radius * 2, knob.top, 
                      z=z_grip, floor=floor, check=whole_way)
    
    if not plan.ok:
        return 'unreachable'

    # Use a small lift to clear the lid surface.
    held, why = pick(r, lambda attempt: plan, retries=1, lift=0.01)
    if held is None:
        return why

    # Execute the slide in small increments to detect end-stops via TCP lag.
    p0, R = r.tcp(), held.R()
    moved = 0.0
    step_size = 0.005
    direction_vec = np.r_[d, 0.0]
    
    # Move along the distance sign
    total_steps = int(abs(dist) / step_size)
    for i in range(1, total_steps + 1):
        x = i * step_size * np.sign(dist)
        # Slower move_line to reduce force on the box
        r.move_line(p0 + direction_vec * x, R, 0.2)
        
        # Check if the actual TCP has lagged behind the target (resistance encountered)
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.007:
            moved = float((r.tcp_measured() - p0) @ direction_vec)
            break
        moved = x
    
    # Relax the robot's effort before letting go to avoid shifting the box.
    r.relax(R)
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved

def run(r, sk, **options):
    # Initial perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        # The box is the largest block on the table.
        box = sc.find('block') 
        # The pedestal is the other block on the table.
        pedestal = sc.find('block', exclude=[box])
        # The knob is needed to move the lid.
        knob = sc.find('knob')
        
        if box is None or pedestal is None or knob is None:
            return s.fail('perception')
        
        # Identify the sliding direction for opening.
        # The lid slides out over the end the knob is near.
        axis = box.axis
        d_open = axis * np.sign((knob.center - box.center) @ axis)

    # Phase 1: Slide the lid open
    with step(r, 'open_lid') as s:
        # Lid slides out roughly 8cm. We use 0.10m as a max.
        res = move_lid(r, knob, d_open, 0.10)
        if isinstance(res, str):
            return s.fail(res)
        s.note(moved=res)

    # Phase 2: Fetch the block
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # After opening, find the block inside.
        # We must exclude the box, pedestal, and the now-visible lid.
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        lid = knob.on if hasattr(knob, 'on') else None
        
        block = sc.find('block', exclude=[box, pedestal, lid])
        if block is None:
            return s.fail('perception')
        
        # Place the block on the pedestal.
        dest = place_on(pedestal, block)
        
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    # Phase 3: Slide the lid closed
    with step(r, 'close_lid') as s:
        # Refresh perception to locate the knob.
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
            
        # Slide in the opposite direction of opening.
        res = move_lid(r, knob, -d_open, 0.10)
        if isinstance(res, str):
            return s.fail(res)
        s.note(moved=res)

    return None
