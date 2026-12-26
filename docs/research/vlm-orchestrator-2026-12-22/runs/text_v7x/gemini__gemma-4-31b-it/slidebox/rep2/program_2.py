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
        # Check every point along the planned linear motion to ensure reachability
        for u in np.linspace(0, 1, 9):
            p, R = plan.tcp_for(np.asarray(spot) + d_3d * by * u)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    # Plan a grasp that is valid for the entire motion
    held, why = pick(r, lambda attempt: plan_grasp(r, spot[:2], width, top, z=spot[2], floor=floor, ref=spot, az=az, check=whole_way,
                                                   first_ok=False, flip=attempt == 1),
                     retries=1, lift=0.0, back_up=0.05, track_max=None)
    if held is None:
        return why

    p0, R = r.tcp(), held.R()
    moved = by
    
    # Move in small increments to detect the end stop via tracking error
    step_size = 0.01 if by > 0 else -0.01
    # We use np.arange to move in steps of 1cm. 
    # We add a small epsilon to abs(by) to ensure the final step is attempted.
    for x in np.arange(step_size, abs(by) + 0.005, 0.01) * np.sign(by):
        r.move_line(p0 + d_3d * x, R, 0.35)
        # If the measured TCP deviates significantly from the target, 
        # it means the part has hit a stop or resistance.
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.006:
            moved = float((r.tcp_measured() - p0) @ d_3d)
            break
    
    # Stop pushing (relax effort) before opening to prevent dragging the box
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
        
        # In the provided scenes, the knob is on the lid/box merged block
        box = sc.get(knob.on)
        if box is None:
            return s.fail('perception')
        
        # The pedestal is the other block (excluding the box)
        pedestal = sc.find('block', exclude=[box])
        if pedestal is None:
            return s.fail('perception')
        
        # The lid slides along the box's long side.
        # The slide direction is from the box center towards the knob.
        # Project the vector from box center to knob center onto the box's long axis.
        slide_dir = np.sign(np.dot(knob.center - box.center, box.axis)) * box.axis

    # Phase 2: Open the lid
    with step(r, 'open_lid') as s:
        # Define grasp parameters for the knob (the part that slides)
        spot = np.r_[knob.center, (knob.top + knob.base) / 2]
        width = 2 * knob.radius
        top = knob.top + 0.005
        floor = knob.base
        # The jaws should be square to the slide direction
        az = np.arctan2(slide_dir[1], slide_dir[0]) + np.pi/2
        
        # Slide the lid open. Max possible is ~8.6cm, so we target 9cm to hit the stop.
        moved_open = along(r, spot, width, top, floor, slide_dir, 0.09, az)
        if isinstance(moved_open, str):
            return s.fail(moved_open)

    # Phase 3: Fetch the block
    with step(r, 'pick_block') as s:
        # Look again to see the block that was hidden inside the box
        sc = see(r)
        # The block inside is the only block that is neither the box nor the pedestal
        block = sc.find('block', exclude=[box, pedestal])
        if block is None:
            return s.fail('perception')
        
        # Target: the block stands on the pedestal
        dest = place_on(pedestal, block)
        
        # Use 'top' grasp to avoid hitting the box walls (approx 4.5 cm tall)
        # The block is approx 3.2 cm tall, providing enough clearance for the top pinch.
        held, why = pick_for(r, block, dest, at='top')
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    # Phase 4: Close the lid
    with step(r, 'close_lid') as s:
        # Recalibrate knob position since it moved in Phase 2
        sc = see(r)
        knob_now = sc.find('knob')
        if knob_now is None:
            return s.fail('perception')
        
        spot_now = np.r_[knob_now.center, (knob_now.top + knob_now.base) / 2]
        # Slide back the exact distance that was opened to ensure it's closed.
        # We subtract a small margin or target fully closed.
        moved_closed = along(r, spot_now, width, top, floor, slide_dir, -moved_open, az)
        if isinstance(moved_closed, str):
            return s.fail(moved_closed)

    return None

