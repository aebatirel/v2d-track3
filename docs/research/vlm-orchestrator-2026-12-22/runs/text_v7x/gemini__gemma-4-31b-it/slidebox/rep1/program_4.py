from lib7x import *
import numpy as np

def move_lid(r, knob, d, dist):
    """
    Grasp the knob of the lid and slide it in direction d for distance dist.
    dist > 0 to open, dist < 0 to close.
    d is a unit xy vector.
    """
    # The closing direction of the jaws should be perpendicular to the sliding direction.
    az_close = np.arctan2(d[0], -d[1]) 
    
    # Knob height is 16-20mm. Grip at mid-height.
    z_grip = knob.top - 0.01
    # The lid top is roughly 20mm below the knob top.
    floor = knob.top - 0.02 
    
    def whole_way(plan):
        """Check if the entire sliding motion is reachable with the chosen grasp."""
        q, worst = plan.q_at, 0.0
        # We check the path from current knob position to target.
        for u in np.linspace(0, 1, 12):
            p_ref = np.r_[knob.center + d * dist * u, floor]
            p, R = plan.tcp_for(p_ref)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    # Try two opposite closing directions to find a reachable grasp.
    plan = None
    for az in [az_close, az_close + np.pi]:
        p = plan_grasp(r, knob.center, knob.radius * 2, knob.top, 
                       z=z_grip, floor=floor, az=az, check=whole_way)
        if p.ok:
            plan = p
            break
    
    if plan is None:
        return 'unreachable'

    # Increase lift to 2cm to ensure the arm is completely clear of the lid/box 
    # before starting the slide, reducing the risk of nudging the box.
    held, why = pick(r, lambda attempt: plan, retries=1, lift=0.02)
    if held is None:
        return why

    p0, R = r.tcp(), held.R()
    moved = 0.0
    step_size = 0.004
    direction_vec = np.r_[d, 0.0]
    
    # Slide in small increments to detect the end-stop via TCP lag.
    total_steps = int(abs(dist) / step_size)
    for i in range(1, total_steps + 1):
        x = i * step_size * np.sign(dist)
        # Slow speed to prevent the box from shifting.
        ok, off = r.move_line(p0 + direction_vec * x, R, 0.3)
        if not ok: 
            break
        # Detect resistance (end-stop) via TCP lag.
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.006:
            moved = float((r.tcp_measured() - p0) @ direction_vec)
            break
        moved = x
    
    # Crucial: Relax robot effort before releasing to avoid pushing the box.
    r.relax(R)
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved

def run(r, sk, **options):
    # Phase 1: Initial perception and opening the lid
    with step(r, 'initial_look') as s:
        sc = see(r)
        # Box is the largest block; pedestal is the other block.
        box = sc.find('block')
        pedestal = sc.find('block', exclude=[box])
        knob = sc.find('knob')
        
        if box is None or pedestal is None or knob is None:
            return s.fail('perception')
        
        # Determine sliding direction (outwards from box center through the knob).
        # The lid slides along the box's long axis.
        axis = box.axis
        d_open = axis * np.sign((knob.center - box.center) @ axis)

    with step(r, 'open_lid') as s:
        # Lid slides out roughly 8cm.
        moved_open = move_lid(r, knob, d_open, 0.085)
        if isinstance(moved_open, str):
            return s.fail(moved_open)
        s.note(moved=moved_open)

    # Phase 2: Fetch the hidden block
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # The block might be misidentified as a 'cup' due to its small size and shape.
        # We look for any small part that is not the box, lid, or pedestal, and is inside the box.
        target_block = None
        for p in sc.parts:
            if p == box or p == pedestal:
                continue
            # Filter for parts that are small (e.g., < 5cm) and near the box center.
            if p.length < 0.05 and np.linalg.norm(p.center - box.center) < 0.10:
                target_block = p
                break
            
        if target_block is None:
            return s.fail('perception')
        
        # Plan to place the block upright on the pedestal.
        dest = place_on(pedestal, target_block)
        
        held, why = pick_for(r, target_block, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    # Phase 3: Close the lid
    with step(r, 'close_lid') as s:
        # Refresh perception to find the knob in its open position.
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
            
        # Slide back exactly the distance it was opened.
        res = move_lid(r, knob, d_open, -moved_open)
        if isinstance(res, str):
            return s.fail(res)
        s.note(moved=res)

    return None

