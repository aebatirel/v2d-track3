from lib7x import *
import numpy as np

def slide_lid(r, knob_center, knob_top, knob_base, d, distance, az):
    """
    Grip the knob and move it by `distance` m along the unit vector d.
    Returns the m moved, or a Why.
    """
    d_3d = np.r_[d, 0.0]
    # The reference point for steering is the knob's center at the lid's surface.
    ref_point = np.r_[knob_center, knob_base]
    
    # Gripping slightly above mid-height of the knob (16-20mm).
    z_pads = knob_base + 0.012 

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
            r, knob_center, 0.022, knob_top + 0.005, z=z_pads, floor=knob_base, ref=ref_point, 
            az=az_list, check=whole_way, first_ok=False
        )

    # lift=0.0 because the lid is on rails; track_max=None for constrained motion.
    held, why = pick(r, get_plan, retries=1, lift=0.0, back_up=0.02, track_max=None)
    if held is None:
        return why
        
    p0, R = r.tcp(), held.R()
    moved = 0.0
    # Use small steps to monitor resistance and prevent dragging the box.
    step_size = 0.003
    for x in np.arange(step_size, distance + 0.001, step_size):
        ok, off = r.move_line(p0 + d_3d * x, R, 0.5)
        # Check for resistance (end stop) via tracking error. 
        # Increased threshold slightly to avoid premature stop due to friction.
        if off > 0.012 or np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.012:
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
        
        # The lid might be seen as a 'lid' (merging knob) or a 'block'.
        lid = sc.find('lid')
        if lid is None:
            # Try to find the part the knob sits on.
            if knob is not None:
                lid = knob.on
            else:
                # If no knob is seen, look for a block that could be the box/lid.
                # The box is the largest block.
                blocks = sc.all('block')
                if blocks:
                    lid = max(blocks, key=lambda b: b.length)
                else:
                    return s.fail('perception')
        
        # Determine knob parameters from either 'knob' part or 'lid' record.
        if knob is not None:
            k_center, k_top, k_base = knob.center, knob.top, knob.base
        elif lid and lid.knob:
            k_center, k_top, k_base = lid.knob.center, lid.knob.top, lid.knob.base_top
        else:
            return s.fail('perception')

        # Pedestal is the small block on the table (block inside box is hidden).
        # Box is the largest, pedestal is the only other visible block.
        all_blocks = sc.all('block', exclude=[lid])
        if not all_blocks:
            return s.fail('perception')
        pedestal = min(all_blocks, key=lambda b: b.length)

    # 2. Open the lid
    # Use the lid's long axis as the sliding direction.
    axis = lid.axis if lid.axis is not None else np.r_[1, 0]
    # d_open must point from the box center towards the knob.
    d_open = axis if (np.array(k_center) - np.array(lid.center)) @ axis > 0 else -axis
    az_open = np.arctan2(d_open[1], d_open[0]) + np.pi/2

    with step(r, 'open_lid') as s:
        # Slide lid out (approx 8-9cm, 0.1m is safe).
        moved_open = slide_lid(r, k_center, k_top, k_base, d_open, 0.1, az_open)
        if isinstance(moved_open, str):
            return s.fail(moved_open)
        s.note(moved=moved_open)

    # 3. Fetch the block from inside the box
    with step(r, 'look_for_block') as s:
        sc = see(r)
        # The block inside is small. The box might be seen as a 'tray' now.
        candidates = sc.all('block', exclude=[lid, pedestal])
        if not candidates:
            # If lid is now seen as a 'lid', exclude it too.
            lid_now = sc.find('lid')
            candidates = sc.all('block', exclude=[lid, pedestal, lid_now])
        if not candidates:
            return s.fail('perception')
        block = min(candidates, key=lambda b: b.length)
        if block.length > 0.05: # Sanity check: shouldn't be the box.
            return s.fail('perception')

    with step(r, 'place_block') as s:
        # Place the block upright on the pedestal.
        dest = place_on(pedestal, block)
        # Use at='top' to clear the box walls (box height ~4.8cm, block height ~3.2cm).
        held, why = pick_for(r, block, dest, at='top')
        if held is None:
            return s.fail(why)
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'look_close') as s:
        sc = see(r)
        knob_now = sc.find('knob')
        lid_now = sc.find('lid')
        
        if knob_now is not None:
            k_center_now, k_top_now, k_base_now = knob_now.center, knob_now.top, knob_now.base
        elif lid_now and lid_now.knob:
            k_center_now, k_top_now, k_base_now = lid_now.knob.center, lid_now.knob.top, lid_now.knob.base_top
        else:
            return s.fail('perception')

    with step(r, 'close_lid') as s:
        # Slide the lid back in.
        d_close = -d_open
        moved_close = slide_lid(r, k_center_now, k_top_now, k_base_now, d_close, 0.1, az_open)
        if isinstance(moved_close, str):
            return s.fail(moved_close)
        s.note(moved=moved_close)

    return None
