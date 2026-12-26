from lib7x import *
import numpy as np

def along(r, spot, width, top, floor, d, by, az):
    """
    Grips a part at `spot` (xyz), moves it by `by` m along unit vector d (xy), 
    and lets go. Returns the actual distance moved or a Why label.
    """
    d_3d = np.r_[d, 0.0]

    def whole_way(plan):
        q, worst = plan.q_at, 0.0
        # Check every point along the planned linear motion
        for u in np.linspace(0, 1, 9):
            p, R = plan.tcp_for(np.asarray(spot) + d_3d * by * u)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    # Plan a grasp that is valid for the whole motion
    # The flip=attempt==1 allows trying the opposite jaw orientation
    held, why = pick(r, lambda attempt: plan_grasp(r, spot[:2], width, top, z=spot[2], floor=floor, ref=spot, az=az, check=whole_way,
                                                   first_ok=False, flip=attempt == 1),
                     retries=1, lift=0.0, back_up=0.05, track_max=None)
    if held is None:
        return why

    p0, R = r.tcp(), held.R()
    moved = by
    # Move in small increments to detect the end stop via tracking error
    step_size = 0.01 if by > 0 else -0.01
    for x in np.arange(step_size, abs(by) + 0.005, 0.01) * np.sign(by):
        r.move_line(p0 + d_3d * x, R, 0.35)
        # If the measured TCP drifts from the target, we've hit resistance
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.006:
            moved = float((r.tcp_measured() - p0) @ d_3d)
            break
    
    # Stop pushing (relax) before opening to avoid dragging the box
    r.relax(R)
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved

def run(r, sk, **options):
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        lid = knob.on
        if lid is None:
            return s.fail('perception')
        
        # The box is the largest block (excluding the lid)
        blocks = sc.all(kind='block', exclude=[lid])
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Sort by size to distinguish box from pedestal
        blocks.sort(key=lambda b: b.length * b.width, reverse=True)
        box = blocks[0]
        pedestal = blocks[1]
        
        # The lid slides along the box's long axis.
        # The sliding direction is from the box center towards the knob.
        dir_to_knob = knob.center - box.center
        slide_dir = np.sign(dir_to_knob @ box.axis) * box.axis

    # Phase 2: Open the lid
    with step(r, 'open_lid') as s:
        # Define grasp parameters for the knob
        spot = np.r_[knob.center, (knob.top + knob.base) / 2]
        width = 2 * knob.radius
        top = knob.top + 0.005
        floor = knob.base
        az = np.arctan2(slide_dir[1], slide_dir[0]) + np.pi/2
        
        # Slide the lid open (~8-9 cm)
        moved_open = along(r, spot, width, top, floor, slide_dir, 0.09, az)
        if isinstance(moved_open, str):
            return s.fail(moved_open)

    # Phase 3: Fetch the block
    with step(r, 'pick_block') as s:
        sc = see(r)
        # The block inside the box is the only block left that isn't the box or pedestal
        block = sc.find('block', exclude=[lid, box, pedestal])
        if block is None:
            return s.fail('perception')
        
        # Target: center the block on the pedestal
        dest = place_on(pedestal, block)
        
        # Use 'top' grasp to avoid hitting the box walls (4.8 cm tall)
        held, why = pick_for(r, block, dest, at='top')
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    # Phase 4: Close the lid
    with step(r, 'close_lid') as s:
        # Recalibrate knob position since the lid moved
        sc = see(r)
        knob_now = sc.find('knob')
        if knob_now is None:
            return s.fail('perception')
        
        spot_now = np.r_[knob_now.center, (knob_now.top + knob_now.base) / 2]
        # Slide back the distance it was opened
        moved_closed = along(r, spot_now, width, top, floor, slide_dir, -moved_open, az)
        if isinstance(moved_closed, str):
            return s.fail(moved_closed)

    return None
