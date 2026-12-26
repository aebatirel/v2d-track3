from lib7x import *
import numpy as np

def along(r, spot, width, top, floor, d, by, az):
    """
    Grip a feature at `spot` (xyz), move it by `by` m along the unit vector d (xy), 
    let go and leave. Returns the m moved, or a Why.
    """
    d_3d = np.r_[d, 0.0]

    def whole_way(plan):
        q, worst = plan.q_at, 0.0
        # Check reachability along the path
        for u in np.linspace(0, 1, 9):
            p, R = plan.tcp_for(np.asarray(spot) + d_3d * by * u)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    # Use lift=0.0 and track_max=None because the lid cannot be lifted
    # back_up allows a small retreat before the linear motion starts
    held, why = pick(r, lambda attempt: plan_grasp(
        r, spot[:2], width, top, z=spot[2], floor=floor, ref=spot, az=az, 
        check=whole_way, first_ok=False, flip=attempt == 1),
        retries=1, lift=0.0, back_up=0.05, track_max=None)
    
    if held is None:
        return why
        
    p0, R = r.tcp(), held.R()
    moved = 0.0
    # Move in small increments to detect the end-stop (resistance)
    step_size = 0.01 * np.sign(by)
    for x in np.arange(step_size, abs(by) + 0.005 * np.sign(by), step_size):
        r.move_line(p0 + d_3d * x, R, 0.35)
        # If the measured TCP deviates from the target, we hit a stop
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.006:
            moved = float((r.tcp_measured() - p0) @ d_3d)
            break
        moved = x
        
    r.relax(R) 
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved

def run(r, sk, **options):
    # 1. Perception: Identify the lid, knob, and pedestal
    with step(r, 'look_initial') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The lid is the part the knob sits on
        lid = knob.on
        if lid is None:
            return s.fail('perception')
        
        # The pedestal is the block on the table that isn't the lid
        pedestal = sc.find('block', exclude=[lid])
        if pedestal is None:
            return s.fail('perception')

    # 2. Open the lid
    # The lid slides out over the end where the knob is located.
    # The direction of motion is from the lid's center to the knob's center.
    d_open = knob.center - lid.center
    d_open /= np.linalg.norm(d_open)
    
    # Parameters for the knob grip
    knob_spot = np.r_[knob.center, knob.top]
    knob_width = knob.radius * 2
    knob_top = knob.top + 0.005
    knob_floor = knob.base # Bottom of the knob
    # Azimuth square to the motion direction (perpendicular to d_open)
    az_open = np.arctan2(d_open[1], d_open[0]) + np.pi/2

    with step(r, 'open_lid') as s:
        # The lid slides out 7.8-8.6 cm. 0.085 is a safe goal distance.
        moved_open = along(r, knob_spot, knob_width, knob_top, knob_floor, d_open, 0.085, az_open)
        if isinstance(moved_open, str):
            return s.fail(moved_open)
        s.note(moved=moved_open)

    # 3. Fetch the block from inside the box
    with step(r, 'look_for_block') as s:
        sc = see(r)
        # The block is now visible inside the box; it's the block that isn't the lid or pedestal
        block = sc.find('block', exclude=[lid, pedestal])
        if block is None:
            return s.fail('perception')

    with step(r, 'place_block') as s:
        # Place the block on the pedestal
        dest = place_on(pedestal, block)
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'look_close') as s:
        sc = see(r)
        # Find the knob again as it has moved
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        knob_spot = np.r_[knob.center, knob.top]

    with step(r, 'close_lid') as s:
        # Push the lid back in the opposite direction of the opening
        d_close = -d_open
        # Distance to close: the distance we opened it, plus a small margin to ensure it's shut
        dist_close = -(moved_open + 0.01)
        moved_close = along(r, knob_spot, knob_width, knob_top, knob_floor, d_close, dist_close, az_open)
        if isinstance(moved_close, str):
            return s.fail(moved_close)
        s.note(moved=moved_close)

    return None
