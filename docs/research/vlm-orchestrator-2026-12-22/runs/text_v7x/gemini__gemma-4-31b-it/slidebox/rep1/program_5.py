from lib7x import *
import numpy as np

def slide_knob(r, knob, d, dist):
    """
    Slides the lid by grasping the knob and moving it.
    d is the unit xy vector of the sliding direction.
    dist is the target distance (positive to open, negative to close).
    """
    # Use a dummy place to leverage pick_for's robust grasp planning for a top-down pick.
    # The knob is small, so a simple place_at its center works.
    dummy_place = place_at(knob.center, z=0)
    
    with step(r, 'pick_knob') as s:
        # pick_for does the look, planning, and grasping.
        held, why = pick_for(r, knob, dummy_place)
        if held is None:
            return s.fail(why)

    # Record starting position and orientation
    p0, R = r.tcp(), held.R()
    direction_vec = np.r_[d, 0.0]
    
    # Slide in small increments to detect the end-stop via TCP lag
    # and avoid pushing the box too hard.
    moved = 0.0
    step_size = 0.005
    # Calculate total steps required for the distance
    total_steps = int(abs(dist) / step_size)
    
    for i in range(1, total_steps + 1):
        x = i * step_size * np.sign(dist)
        # move_line returns (ok, offset). We use a slow speed to minimize box shift.
        ok, off = r.move_line(p0 + direction_vec * x, R, 0.2)
        if not ok:
            break
        
        # Detect resistance (end-stop) when the measured TCP lags behind the commanded TCP.
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.007:
            moved = float((r.tcp_measured() - p0) @ direction_vec)
            break
        moved = x

    # Relax robot effort before releasing to prevent a 'spring' effect that shifts the box.
    r.relax(R)
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved

def run(r, sk, **options):
    # Phase 1: Perception and Opening the Lid
    with step(r, 'initial_look') as s:
        sc = see(r)
        # The box is the largest block, the pedestal is the other.
        box = sc.find('block')
        pedestal = sc.find('block', exclude=[box])
        knob = sc.find('knob')
        
        if box is None or pedestal is None or knob is None:
            return s.fail('perception')
        
        # The lid slides along the box's long axis.
        # Direction is from the box center towards the knob.
        axis = box.axis
        d_open = axis * np.sign((knob.center - box.center) @ axis)

    with step(r, 'open_lid') as s:
        # Lid slides out approx 8cm.
        moved_open = slide_knob(r, knob, d_open, 0.085)
        if isinstance(moved_open, str):
            return s.fail(moved_open)
        s.note(moved=moved_open)

    # Phase 2: Fetch the Block from the box
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # The block is small and located inside the box.
        # We search for the block (should be seen as 'block' or similar) near the box.
        target_block = None
        for p in sc.parts:
            if p == box or p == pedestal:
                continue
            # Block is small (~2cm) and near the box center.
            if p.length < 0.05 and np.linalg.norm(p.center - box.center) < 0.10:
                target_block = p
                break
        
        if target_block is None:
            return s.fail('perception')
        
        # Place the block upright on the pedestal.
        dest = place_on(pedestal, target_block)
        
        # Use pick_for to find the best grasp for this destination.
        held, why = pick_for(r, target_block, dest)
        if held is None:
            return s.fail(why)
        
        # Perform the placement.
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    # Phase 3: Close the Lid
    with step(r, 'close_lid') as s:
        # Refresh perception to locate the knob in its open position.
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
            
        # Slide the lid back the distance it was opened.
        res = slide_knob(r, knob, d_open, -moved_open)
        if isinstance(res, str):
            return s.fail(res)
        s.note(moved=res)

    return None
