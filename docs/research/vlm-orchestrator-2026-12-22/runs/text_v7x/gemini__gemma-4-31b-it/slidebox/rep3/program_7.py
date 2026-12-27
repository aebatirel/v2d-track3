from lib7x import *
import numpy as np

def slide_lid(r, spot_xy, width, top, floor, d, distance, az):
    """
    Grip a feature at spot_xy (xy), move it by `distance` m along the unit vector d (xy), 
    let go and leave. Returns the m moved, or a Why.
    """
    d_3d = np.r_[d, 0.0]
    # Knob is 16-20mm tall. Gripping mid-height.
    z_pads = floor + 0.008 
    
    # The reference point for steering is the knob's center at the lid's surface.
    ref_point = np.r_[spot_xy, floor]

    def whole_way(plan):
        q, worst = plan.q_at, 0.0
        # Verify reachability along the trajectory to avoid abrupt stops/movements.
        for u in np.linspace(0, 1, 12):
            p, R = plan.tcp_for(ref_point + d_3d * distance * u)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    # Try both sides of the knob.
    az_list = [az, az + np.pi]
    
    def get_plan(attempt):
        return plan_grasp(
            r, spot_xy, width, top, z=z_pads, floor=floor, ref=ref_point, 
            az=az_list, check=whole_way, first_ok=False
        )

    # lift=0.0 because the lid is on rails; track_max=None for constrained motion.
    held, why = pick(r, get_plan, retries=1, lift=0.0, back_up=0.03, track_max=None)
    if held is None:
        return why
        
    p0, R = r.tcp(), held.R()
    moved = 0.0
    # Use small steps and a sensitive resistance check to avoid dragging the box.
    step_size = 0.002
    for x in np.arange(step_size, distance + 0.001, step_size):
        # Slow down move_line (T=0.4) to minimize inertial force on the box.
        ok, off = r.move_line(p0 + d_3d * x, R, 0.4)
        # Check for resistance via tracking error or measured lag.
        if off > 0.006 or np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.006:
            moved = float((r.tcp_measured() - p0) @ d_3d)
            break
        moved = x
        
    r.relax(R) 
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved

def get_knob_info(sc):
    """Find the knob and return its center, top, base (lid top), and parent object."""
    knob_part = sc.find('knob')
    if knob_part:
        return knob_part.center, knob_part.top, knob_part.base, knob_part
    
    lid_part = sc.find('lid')
    if lid_part and lid_part.knob:
        k = lid_part.knob
        return k.center, k.top, k.base_top, lid_part
    
    return None, None, None, None

def run(r, sk, **options):
    # 1. Initial Perception
    with step(r, 'look_initial') as s:
        sc = see(r)
        k_center, k_top, k_base, k_obj = get_knob_info(sc)
        if k_center is None:
            return s.fail('perception')
        
        # Determine which part is the lid.
        lid = k_obj.on if k_obj.kind == 'knob' else k_obj
        if lid is None:
            return s.fail('perception')
        
        # Identify the pedestal (the only small block visible on the table at start).
        blocks = sc.all('block', exclude=[lid])
        if not blocks:
            return s.fail('perception')
        pedestal = min(blocks, key=lambda b: b.length)

    # 2. Open the lid
    # Knob is at the end that slides out. Vector from lid center to knob is the open direction.
    d_open_vec = np.array(k_center) - np.array(lid.center)
    norm_open = np.linalg.norm(d_open_vec)
    if norm_open < 1e-3:
        return s.fail('perception')
    d_open = d_open_vec / norm_open
    az_open = np.arctan2(d_open[1], d_open[0]) + np.pi/2

    with step(r, 'open_lid') as s:
        # Slide lid out (~8cm).
        moved_open = slide_lid(r, k_center, 0.02, k_top + 0.005, k_base, d_open, 0.1, az_open)
        if isinstance(moved_open, str):
            return s.fail(moved_open)
        s.note(moved=moved_open)

    # 3. Fetch the block from inside the box
    with step(r, 'look_for_block') as s:
        sc = see(r)
        # Target block is a small square block (~2cm).
        candidates = sc.all('block', exclude=[lid, pedestal])
        if not candidates:
            # Box might be identified as tray/rack; find smallest remaining block.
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
        k_center_c, k_top_c, k_base_c, _ = get_knob_info(sc)
        if k_center_c is None:
            return s.fail('perception')

    with step(r, 'close_lid') as s:
        # Push the lid back in the opposite direction of opening.
        d_close = -d_open
        # Move enough to ensure it closes (~10cm).
        moved_close = slide_lid(r, k_center_c, 0.02, k_top_c + 0.005, k_base_c, d_close, 0.1, az_open)
        if isinstance(moved_close, str):
            return s.fail(moved_close)
        s.note(moved=moved_close)

    return None
