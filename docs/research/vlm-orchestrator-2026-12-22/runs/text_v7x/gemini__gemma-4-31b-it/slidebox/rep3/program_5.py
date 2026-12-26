from lib7x import *
import numpy as np

def slide_lid(r, spot_xy, width, top, floor, d, distance, az):
    """
    Grip a feature at spot_xy (xy), move it by `distance` m along the unit vector d (xy), 
    let go and leave. Returns the m moved, or a Why.
    """
    d_3d = np.r_[d, 0.0]
    # The z of the pads' middle. Knob is ~2cm tall. Grip it slightly above the floor.
    # Using floor + 0.01 since the knob is 16-20mm tall.
    z_pads = floor + 0.01 
    
    # The reference point for steering is the knob's center at the floor height.
    ref_point = np.r_[spot_xy, floor]

    def whole_way(plan):
        q, worst = plan.q_at, 0.0
        # Verify reachability along the sliding trajectory.
        for u in np.linspace(0, 1, 12):
            p, R = plan.tcp_for(ref_point + d_3d * distance * u)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.005, 50 * worst

    # Try both sides of the knob for the grasp.
    az_list = [az, az + np.pi]
    
    def get_plan(attempt):
        return plan_grasp(
            r, spot_xy, width, top, z=z_pads, floor=floor, ref=ref_point, 
            az=az_list, check=whole_way, first_ok=False
        )

    # lift=0.0 because the lid is constrained by rails.
    # back_up is used to ensure we don't hit the lid while approaching.
    held, why = pick(r, get_plan, retries=1, lift=0.0, back_up=0.03, track_max=None)
    
    if held is None:
        return why
        
    p0, R = r.tcp(), held.R()
    moved = 0.0
    # Move in small increments to detect the end-stop (resistance).
    step_size = 0.005
    # We move up to 'distance', but we must stop if we hit the end-stop.
    for x in np.arange(step_size, distance + 0.005, step_size):
        r.move_line(p0 + d_3d * x, R, 0.3)
        # Resistance check: if measured TCP lags significantly behind the target.
        # Increased threshold to 10mm to be less sensitive to jitter.
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.010:
            moved = float((r.tcp_measured() - p0) @ d_3d)
            break
        moved = x
        
    r.relax(R) 
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved

def get_knob_info(sc):
    """Helper to find knob and its properties regardless of how it's seen."""
    knob_part = sc.find('knob')
    if knob_part:
        return knob_part.center, knob_part.top, knob_part.base, knob_part
    
    lid_part = sc.find('lid')
    if lid_part and lid_part.knob:
        k = lid_part.knob
        # In lid.knob record, 'base_top' is the plate's top.
        return k.center, k.top, k.base_top, lid_part
    
    return None, None, None, None

def run(r, sk, **options):
    # 1. Initial Perception
    with step(r, 'look_initial') as s:
        sc = see(r)
        k_center, k_top, k_base, k_obj = get_knob_info(sc)
        if k_center is None:
            return s.fail('perception')
        
        # Identify the lid: if k_obj is a Part, it has .on. Otherwise k_obj is a lid Part.
        if k_obj.kind == 'knob':
            lid = k_obj.on
        else:
            lid = k_obj
            
        if lid is None:
            return s.fail('perception')
        
        # Pedestal: smallest block. 
        # Block sizes: Target block (~2cm), Pedestal (~3.5cm), Box (~11cm).
        blocks = sc.all('block', exclude=[lid])
        if not blocks:
            return s.fail('perception')
        
        # The target block might be hidden. Pedestal is the smallest block on the table.
        # We exclude the box (the largest).
        sorted_blocks = sorted(blocks, key=lambda b: b.length)
        pedestal = sorted_blocks[0]
        # If there are multiple, the pedestal is usually the smallest one not inside the box.
        # But at start, only pedestal and box are likely visible blocks.

    # 2. Open the lid
    # The lid slides out over the end where the knob is located.
    d_open_vec = np.array(k_center) - np.array(lid.center)
    norm_open = np.linalg.norm(d_open_vec)
    if norm_open < 1e-3:
        return s.fail('perception')
    d_open = d_open_vec / norm_open
    
    # Azimuth square to the motion direction.
    az_open = np.arctan2(d_open[1], d_open[0]) + np.pi/2

    with step(r, 'open_lid') as s:
        # Lid opens ~8 cm.
        moved_open = slide_lid(
            r, k_center, 0.02, k_top + 0.005, 
            k_base, d_open, 0.09, az_open
        )
        if isinstance(moved_open, str):
            return s.fail(moved_open)
        s.note(moved=moved_open)

    # 3. Fetch the block from inside the box
    with step(r, 'look_for_block') as s:
        sc = see(r)
        # Filter blocks: Target block is small (~2cm), Pedestal is medium (~3.5cm), Box is large (~11cm).
        candidates = sc.all('block', exclude=[lid, pedestal])
        if not candidates:
            # The box might be seen as a tray now.
            candidates = sc.all('block', exclude=[pedestal])
        
        if not candidates:
            return s.fail('perception')
        
        # Target block is the smallest.
        block = min(candidates, key=lambda b: b.length)
        if block.length > 0.05:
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
        k_center_c, k_top_c, k_base_c, _ = get_knob_info(sc)
        if k_center_c is None:
            return s.fail('perception')

    with step(r, 'close_lid') as s:
        # Push the lid back in the opposite direction.
        d_close = -d_open
        # Close distance is exactly what we opened plus a small margin to ensure it's shut.
        dist_close = moved_open + 0.005
        moved_close = slide_lid(
            r, k_center_c, 0.02, k_top_c + 0.005, 
            k_base_c, d_close, dist_close, az_open
        )
        if isinstance(moved_close, str):
            return s.fail(moved_close)
        s.note(moved=moved_close)

    return None

