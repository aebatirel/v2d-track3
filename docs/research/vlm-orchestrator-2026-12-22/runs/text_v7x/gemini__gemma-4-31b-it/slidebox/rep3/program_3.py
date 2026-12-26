from lib7x import *
import numpy as np

def along(r, spot_xy, width, top, floor, d, by, az):
    """
    Grip a feature at spot_xy (xy), move it by `by` m along the unit vector d (xy), 
    let go and leave. Returns the m moved, or a Why.
    """
    d_3d = np.r_[d, 0.0]
    # The z of the pads' middle. Knob is ~2cm tall. Grip it low to stay in workspace.
    # Lid top is approx 'floor'.
    z_pads = floor + 0.01 
    
    # The reference point for steering is the knob's center at the floor height.
    ref_point = np.r_[spot_xy, floor]

    def whole_way(plan):
        q, worst = plan.q_at, 0.0
        # Verify reachability along the trajectory.
        # The trajectory is the reference point moving along d.
        for u in np.linspace(0, 1, 12):
            p, R = plan.tcp_for(ref_point + d_3d * by * u)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.005, 50 * worst

    # Try both sides of the knob.
    az_list = [az, az + np.pi]
    
    # pick() takes a function that returns a plan.
    def get_plan(attempt):
        # On second attempt, we can try flip=True if needed, but plan_grasp 
        # with az_list usually covers it.
        return plan_grasp(
            r, spot_xy, width, top, z=z_pads, floor=floor, ref=ref_point, 
            az=az_list, check=whole_way, first_ok=False
        )

    # lift=0.0 because the lid is constrained by rails.
    held, why = pick(r, get_plan, retries=1, lift=0.0, back_up=0.03, track_max=None)
    
    if held is None:
        return why
        
    p0, R = r.tcp(), held.R()
    moved = 0.0
    # Move in small increments to detect the end-stop (resistance).
    # Lid slides 7.8-8.6 cm.
    step_size = 0.01 * np.sign(by)
    for x in np.arange(step_size, abs(by) + 0.005 * np.sign(by), step_size):
        r.move_line(p0 + d_3d * x, R, 0.3)
        # Resistance check: if measured TCP lags behind the target.
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.007:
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
        
        # The lid is the part the knob sits on.
        lid = knob.on
        if lid is None:
            return s.fail('perception')
        
        # The pedestal is the block on the table that isn't the lid/box.
        # The box itself might be seen as a 'block' (id 1 in traces) or 'tray'.
        # We want the smaller block (the pedestal).
        blocks = sc.all('block', exclude=[lid])
        if not blocks:
            return s.fail('perception')
        # Pedestal is small (3-4cm), Box is large (11cm).
        pedestal = min(blocks, key=lambda b: b.length)
        if pedestal is None:
            return s.fail('perception')

    # 2. Open the lid
    # The lid slides out over the end where the knob is located.
    # d_open is the direction from the box center to the knob.
    d_open = knob.center - lid.center
    d_open /= np.linalg.norm(d_open)
    
    # Azimuth square to the motion direction (perpendicular to d_open).
    az_open = np.arctan2(d_open[1], d_open[0]) + np.pi/2

    with step(r, 'open_lid') as s:
        # Lid opens ~8 cm.
        moved_open = along(
            r, knob.center, knob.radius * 2, knob.top + 0.005, 
            knob.base, d_open, 0.085, az_open
        )
        if isinstance(moved_open, str):
            return s.fail(moved_open)
        s.note(moved=moved_open)

    # 3. Fetch the block from inside the box
    with step(r, 'look_for_block') as s:
        sc = see(r)
        # The block is the one that isn't the lid or pedestal.
        # We exclude the box as well if it's still labeled a block.
        block = sc.find('block', exclude=[lid, pedestal])
        if block is None:
            return s.fail('perception')

    with step(r, 'place_block') as s:
        # Place the block on the pedestal.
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
        # Find the knob again as it has moved.
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')

    with step(r, 'close_lid') as s:
        # Push the lid back in the opposite direction.
        d_close = -d_open
        # Close distance: what we opened, plus a small margin to ensure it's shut.
        dist_close = -(moved_open + 0.01)
        moved_close = along(
            r, knob.center, knob.radius * 2, knob.top + 0.005, 
            knob.base, d_close, dist_close, az_open
        )
        if isinstance(moved_close, str):
            return s.fail(moved_close)
        s.note(moved=moved_close)

    return None

