from lib7x import *
import numpy as np

def slide_knob(r, knob, d, dist):
    """
    Slides the lid by grasping the knob and moving it.
    d is the unit xy vector of the sliding direction.
    dist is the target distance (positive to open, negative to close).
    """
    # The knob is a small cylindrical part. We use plan_grasp and pick directly
    # to avoid the 'occupied' check of pick_for, as the knob is on the box.
    spot = np.r_[knob.center, knob.top]
    width = knob.length
    # We want to grasp the knob near its top.
    z_grasp = knob.top - 0.01 
    # The lid surface is the 'floor' for the grasp.
    floor = knob.top - knob.length
    
    # Use the directions square to the sliding direction for the jaws.
    # d is the sliding direction; the jaws should close across the knob's axis.
    az_grasp = np.arctan2(d[1], d[0]) + np.pi / 2

    def find_grasp(attempt):
        # Try two opposite azimuths for the grasp.
        az = [az_grasp, az_grasp + np.pi] if attempt == 0 else [az_grasp, az_grasp + np.pi]
        return plan_grasp(r, knob.center, width, knob.top + 0.005, z=z_grasp, floor=floor, ref=spot, az=az)

    with step(r, 'pick_knob') as s:
        # Lift=0 because we are sliding, not lifting the lid off.
        held, why = pick(r, find_grasp, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)

    # Record starting position and orientation
    p0, R = r.tcp(), held.R()
    direction_vec = np.r_[d, 0.0]
    
    # Slide in small increments to detect the end-stop via TCP lag
    # and avoid pushing the box too hard.
    moved = 0.0
    step_size = 0.005
    total_steps = int(abs(dist) / step_size)
    
    for i in range(1, total_steps + 1):
        x = i * step_size * np.sign(dist)
        # move_line is used for a straight path.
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
        # Determine sliding direction from box center to knob.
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
        # Search for the small block now that the lid is open.
        target_block = None
        for p in sc.parts:
            if p == box or p == pedestal:
                continue
            # The block is small (~2cm) and located inside the box area.
            if p.length < 0.05 and np.linalg.norm(p.center - box.center) < 0.10:
                target_block = p
                break
        
        if target_block is None:
            return s.fail('perception')
        
        # Place the block upright on the pedestal.
        # The pedestal is a block; place_on puts the target on its top surface.
        dest = place_on(pedestal, target_block)
        
        # pick_for ensures the grasp is compatible with the final destination pose.
        held, why = pick_for(r, target_block, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    # Phase 3: Close the Lid
    with step(r, 'close_lid') as s:
        # Refresh perception to find the knob in its open position.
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
