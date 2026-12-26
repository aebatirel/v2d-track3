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

    # Use a low lift to avoid dragging the box while gripping the knob
    held, why = pick(r, lambda attempt: plan_grasp(
        r, spot[:2], width, top, z=spot[2], floor=floor, ref=spot, az=az, 
        check=whole_way, first_ok=False, flip=attempt == 1),
        retries=1, lift=0.0, back_up=0.05, track_max=None)
    
    if held is None:
        return why
        
    p0, R = r.tcp(), held.R()
    moved = 0.0
    # Move in small increments to detect the end-stop
    step_size = 0.01 * np.sign(by)
    for x in np.arange(step_size, abs(by) + 0.005 * np.sign(by), step_size):
        r.move_line(p0 + d_3d * x, R, 0.35)
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.006:
            # End stop reached
            moved = float((r.tcp_measured() - p0) @ d_3d)
            break
        moved = x
        
    r.relax(R) 
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved

def run(r, sk, **options):
    # 1. Perception: Find the lid, box and pedestal
    with step(r, 'look_initial') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The box is the block the lid is on, or the block nearest to it
        box = lid.on if lid.on else sc.find('block', near=lid.center)
        if box is None:
            return s.fail('perception')
        
        # The pedestal is the other block on the table
        pedestal = sc.find('block', exclude=[box])
        if pedestal is None:
            return s.fail('perception')

    # 2. Open the lid
    # The lid slides out over the end nearest the knob.
    # The direction to open is from the box center to the knob center.
    d_open = lid.knob.center - box.center
    d_open /= np.linalg.norm(d_open)
    
    # Setup parameters for the knob grip
    knob_spot = np.r_[lid.knob.center, lid.knob.top]
    knob_width = lid.knob.radius * 2
    knob_top = lid.knob.top + 0.005
    knob_floor = lid.knob.base
    # Azimuth square to the motion direction
    az_open = np.arctan2(d_open[1], d_open[0]) + np.pi/2

    with step(r, 'open_lid') as s:
        # Move approximately 8.5 cm (range 7.8-8.6 cm)
        moved_open = along(r, knob_spot, knob_width, knob_top, knob_floor, d_open, 0.085, az_open)
        if isinstance(moved_open, str):
            return s.fail(moved_open)
        s.note(moved=moved_open)

    # 3. Fetch the block
    with step(r, 'look_for_block') as s:
        sc = see(r)
        # Find the small block inside the box (not the box or pedestal)
        block = sc.find('block', exclude=[box, pedestal])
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
    # Recalculate the knob's current position
    with step(r, 'look_close') as s:
        sc = see(r)
        lid = sc.get(lid)
        if lid is None:
            return s.fail('perception')
        knob_spot = np.r_[lid.knob.center, lid.knob.top]

    with step(r, 'close_lid') as s:
        # Move back by the distance opened plus a small margin to ensure it is closed
        d_close = -d_open
        dist_close = -(moved_open + 0.01)
        moved_close = along(r, knob_spot, knob_width, knob_top, knob_floor, d_close, dist_close, az_open)
        if isinstance(moved_close, str):
            return s.fail(moved_close)
        s.note(moved=moved_close)

    return None

