from lib7x import *
import numpy as np

def slide_lid(r, spot_xy, width, top, floor, d, distance, az):
    """
    Grip the knob at spot_xy, move it by `distance` m along the unit vector d, 
    let go and leave. Returns the m moved, or a Why.
    """
    d_3d = np.r_[d, 0.0]
    # The reference point for steering is the knob's center at the lid's surface.
    ref_point = np.r_[spot_xy, floor]
    
    # Gripping mid-height of the knob (knob height is 16-20mm).
    z_pads = floor + 0.008 

    def whole_way(plan):
        q, worst = plan.q_at, 0.0
        # Verify reachability along the entire expected trajectory.
        for u in np.linspace(0, 1, 12):
            p, R = plan.tcp_for(ref_point + d_3d * distance * u)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    # Try both sides of the knob for the grasp.
    az_list = [az, az + np.pi]
    
    def get_plan(attempt):
        return plan_grasp(
            r, spot_xy, width, top, z=z_pads, floor=floor, ref=ref_point, 
            az=az_list, check=whole_way, first_ok=False
        )

    # lift=0.0 because the lid is on rails; track_max=None for constrained motion.
    held, why = pick(r, get_plan, retries=1, lift=0.0, back_up=0.02, track_max=None)
    if held is None:
        return why
        
    p0, R = r.tcp(), held.R()
    moved = 0.0
    # Use small steps to monitor resistance and prevent dragging the box.
    step_size = 0.002
    for x in np.arange(step_size, distance + 0.001, step_size):
        # Move slowly to minimize inertial forces.
        ok, off = r.move_line(p0 + d_3d * x, R, 0.5)
        # Check for resistance (end stop) via tracking error.
        if off > 0.008 or np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.008:
            moved = float((r.tcp_measured() - p0) @ d_3d)
            break
        moved = x
        
    r.relax(R) 
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved

def run(r, sk, **options):
    # 1. Initial Perception
    with step(r, 'look_initial') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The lid might be seen as a 'lid' or 'block' (if it merges with the box).
        lid = sc.find('lid')
        if lid is None:
            lid = knob.on
        if lid is None:
            return s.fail('perception')
        
        # Pedestal is the only small block on the table (block is ~2cm, pedestal ~3.5cm, box ~11cm).
        blocks = sc.all('block', exclude=[lid])
        if not blocks:
            return s.fail('perception')
        pedestal = min(blocks, key=lambda b: b.length)

    # 2. Open the lid
    # Use the lid's long axis as the sliding direction to avoid dragging the box.
    axis = lid.axis
    k_center = knob.center
    # d_open must point from the box center towards the knob.
    d_open = axis if (np.array(k_center) - np.array(lid.center)) @ axis > 0 else -axis
    az_open = np.arctan2(d_open[1], d_open[0]) + np.pi/2

    with step(r, 'open_lid') as s:
        # Slide lid out (max 10cm to ensure it's fully open).
        # Knob width is ~2cm; top is knob.top; floor is lid's top surface (knob.base).
        moved_open = slide_lid(r, k_center, 0.02, knob.top + 0.005, knob.base, d_open, 0.1, az_open)
        if isinstance(moved_open, str):
            return s.fail(moved_open)
        s.note(moved=moved_open)

    # 3. Fetch the block from inside the box
    with step(r, 'look_for_block') as s:
        sc = see(r)
        # Find the small block inside the box.
        candidates = sc.all('block', exclude=[lid, pedestal])
        if not candidates:
            # If the box was seen as a tray, the block might be the only remaining block.
            candidates = sc.all('block', exclude=[pedestal])
        if not candidates:
            return s.fail('perception')
        block = min(candidates, key=lambda b: b.length)
        if block.length > 0.05:
            return s.fail('perception')

    with step(r, 'place_block') as s:
        # Place the block upright on the pedestal.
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
        knob_now = sc.find('knob')
        if knob_now is None:
            return s.fail('perception')
        k_center_now = knob_now.center

    with step(r, 'close_lid') as s:
        # Push the lid back along the same axis in the opposite direction.
        d_close = -d_open
        moved_close = slide_lid(r, k_center_now, 0.02, knob_now.top + 0.005, knob_now.base, d_close, 0.1, az_open)
        if isinstance(moved_close, str):
            return s.fail(moved_close)
        s.note(moved=moved_close)

    return None
