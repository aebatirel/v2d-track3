from lib7x import *
import numpy as np

def slide_lid(r, knob_center, knob_top, knob_base, d, distance, az, threshold=0.020):
    """
    Grip the knob and move it by `distance` m along the unit vector d.
    Returns the m moved, or a Why.
    """
    d_3d = np.r_[d, 0.0]
    # Reference point for steering is the knob's center at the lid's surface.
    ref_point = np.r_[knob_center, knob_base]
    
    # Gripping the knob: 16-20mm tall. Pads centered slightly above the base.
    z_pads = knob_base + 0.010 

    def whole_way(plan):
        q, worst = plan.q_at, 0.0
        # Check reachability for the entire desired motion
        for u in np.linspace(0, 1, 12):
            p, R = plan.tcp_for(ref_point + d_3d * distance * u)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    # Try both sides of the knob for the grasp.
    az_list = [az, az + np.pi]
    
    def get_plan(attempt):
        return plan_grasp(
            r, knob_center, 0.022, knob_top + 0.005, z=z_pads, floor=knob_base, ref=ref_point, 
            az=az_list, check=whole_way, first_ok=False
        )

    # lift=0.0 because the lid is on rails; track_max=None for constrained motion.
    held, why = pick(r, get_plan, retries=1, lift=0.0, back_up=0.01, track_max=None)
    if held is None:
        return why
        
    # Settle before starting the loop to avoid initial tracking lag
    p0, R = r.tcp(), held.R()
    r.move_line(p0, R, 0.1)
    
    moved = 0.0
    step_size = 0.005
    abs_dist = abs(distance)
    sign = np.sign(distance)
    
    if abs_dist < 0.001:
        r.open(held.plan.gap_open)
        r.lift(0.05, R, 0.8)
        r.home()
        return 0.0

    for x in np.arange(step_size, abs_dist + 0.001, step_size):
        target = p0 + d_3d * (x * sign)
        r.move_line(target, R, 0.2)
        
        # Check tracking error after the move. 
        # threshold=20mm allows some rail play but detects hard end-stops.
        if np.linalg.norm(r.tcp_measured() - target) > threshold:
            # Calculate how much we actually moved
            moved = float((r.tcp_measured() - p0) @ d_3d)
            break
        moved = x * sign
        
    r.relax(R) 
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved

def get_knob_info(sc):
    """Helper to find knob coordinates regardless of whether it's classified as 'knob' or 'lid'."""
    knob = sc.find('knob')
    if knob:
        return knob.center, knob.top, knob.base
    lid = sc.find('lid')
    if lid and lid.knob:
        return lid.knob.center, lid.knob.top, lid.knob.base_top
    return None, None, None

def run(r, sk, **options):
    # 1. Initial Perception
    with step(r, 'look_initial') as s:
        r.home()
        sc = see(r)
        # The box is the largest block or a tray.
        all_blocks = sc.all('block')
        tray = sc.find('tray')
        if tray:
            box = tray
        elif all_blocks:
            box = max(all_blocks, key=lambda b: b.length)
        else:
            return s.fail('perception')
        
        k_center, k_top, k_base = get_knob_info(sc)
        if k_center is None:
            return s.fail('perception')
        
        # The pedestal is a block on the table that isn't the box.
        pedestal_candidates = sc.all('block', exclude=[box])
        if not pedestal_candidates:
            return s.fail('perception')
        pedestal = min(pedestal_candidates, key=lambda b: b.length)

    # 2. Open the lid
    # Use the box's axis (long side) for precise sliding direction to avoid moving the box.
    box_axis = box.axis if box.axis is not None else box.box.u
    d_vec = np.array(k_center) - np.array(box.center)
    # Slide direction is along the box's long axis, towards the knob's end.
    d_open = box_axis * np.sign(d_vec @ box_axis)
    # Grasp azimuth is perpendicular to the sliding direction.
    az_open = np.arctan2(d_open[1], d_open[0]) + np.pi/2

    with step(r, 'open_lid') as s:
        # Slide lid out (max distance 10cm to ensure it's fully open).
        moved_open = slide_lid(r, k_center, k_top, k_base, d_open, 0.1, az_open)
        if isinstance(moved_open, str):
            return s.fail(moved_open)
        s.note(moved=moved_open)

    # 3. Fetch the block from inside the box
    with step(r, 'look_for_block') as s:
        r.home()
        sc = see(r)
        # Update box/pedestal IDs
        box_now = sc.find('tray') or sc.find('block', exclude=[pedestal])
        if box_now is None:
            return s.fail('perception')
        
        # Target block is likely the only other small block left.
        candidates = sc.all('block', exclude=[pedestal, box_now])
        if not candidates:
            # If not seen, try to find the smallest block regardless of exclude.
            candidates = sc.all('block')
            # Filter out the known pedestal and box (by size).
            candidates = [c for c in candidates if c.length < 0.05]
        
        if not candidates:
            return s.fail('perception')
        block = min(candidates, key=lambda b: b.length)

    with step(r, 'place_block') as s:
        # Update pedestal.
        pedestal_now = sc.get(pedestal)
        if pedestal_now is None:
            pedestal_now = sc.find('block', exclude=[box_now, block])
            if pedestal_now is None:
                return s.fail('perception')
        
        dest = place_on(pedestal_now, block)
        # Use a stable mid-height grasp.
        held, why = pick_for(r, block, dest, at='auto', pads_above=0.01)
        if held is None:
            held, why = pick_for(r, block, dest, at='top', pads_above=0.01)
            if held is None:
                return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'look_close') as s:
        r.home()
        sc = see(r)
        k_center_now, k_top_now, k_base_now = get_knob_info(sc)
        if k_center_now is None:
            return s.fail('perception')

    with step(r, 'close_lid') as s:
        # Slide the lid back in. Use a tighter threshold to stop exactly at the end stop.
        d_close = -d_open
        # Move the distance it was opened + a bit extra to be sure it's closed.
        # Using a smaller threshold for closing to prevent pushing the box.
        moved_close = slide_lid(r, k_center_now, k_top_now, k_base_now, d_close, -abs(moved_open) - 0.01, az_open, threshold=0.015)
        if isinstance(moved_close, str):
            return s.fail(moved_close)
        s.note(moved=moved_close)

    return None

