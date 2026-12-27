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
    
    # Gripping the knob: it is 16-20mm tall.
    z_pads = knob_base + 0.010 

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
    # Settle move to ensure the arm is stable before starting the slide.
    r.move_line(p0, R, 0.2)
    
    moved = 0.0
    # Use small steps to monitor resistance (end stop) via tracking error.
    step_size = 0.004
    for x in np.arange(step_size, distance + 0.001, step_size):
        ok, off = r.move_line(p0 + d_3d * x, R, 0.4)
        # A tracking error > 15mm usually indicates an end stop.
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.015:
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
        # The box is usually the largest block seen at the start.
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception')
        box = max(all_blocks, key=lambda b: b.length)
        
        knob = sc.find('knob')
        # Identify the lid. It may be seen as 'lid' or 'block' (merging with knob).
        lid = sc.find('lid')
        if lid is None:
            if knob is not None:
                lid = knob.on
            else:
                return s.fail('perception')
        
        # Determine knob parameters.
        if knob is not None:
            k_center, k_top, k_base = knob.center, knob.top, knob.base
        elif lid and lid.knob:
            k_center, k_top, k_base = lid.knob.center, lid.knob.top, lid.knob.base_top
        else:
            return s.fail('perception')

        # Pedestal is the smaller block on the table.
        blocks_on_table = sc.all('block', exclude=[box, lid])
        if not blocks_on_table:
            return s.fail('perception')
        pedestal = min(blocks_on_table, key=lambda b: b.length)
        
        # Save box height for the block extraction.
        box_top = box.top

    # 2. Open the lid
    # The lid slides along the box's long axis.
    axis = lid.axis if lid.axis is not None else np.r_[1, 0]
    # d_open must point from the box center towards the knob's side.
    d_open = axis if (np.array(k_center) - np.array(lid.center)) @ axis > 0 else -axis
    az_open = np.arctan2(d_open[1], d_open[0]) + np.pi/2

    with step(r, 'open_lid') as s:
        # Slide lid out (approx 8-9cm).
        moved_open = slide_lid(r, k_center, k_top, k_base, d_open, 0.1, az_open)
        if isinstance(moved_open, str):
            return s.fail(moved_open)
        s.note(moved=moved_open)

    # 3. Fetch the block from inside the box
    with step(r, 'look_for_block') as s:
        sc = see(r)
        # The block inside is small. Exclude the known box, lid, and pedestal.
        candidates = sc.all('block', exclude=[box, pedestal])
        # The lid might have changed id or kind (seen as block/lid).
        lid_now = sc.find('lid')
        if lid_now:
            candidates = [c for c in candidates if c != lid_now]
            
        if not candidates:
            return s.fail('perception')
        block = min(candidates, key=lambda b: b.length)
        if block.length > 0.05: # Should not be the box.
            return s.fail('perception')

    with step(r, 'place_block') as s:
        dest = place_on(pedestal, block)
        # Use at='top' and pads_above to clear the box walls (~4.8cm).
        # Block is ~3.2cm tall. Pads must be above box walls to enter.
        held, why = pick_for(r, block, dest, at='top', pads_above=box_top + 0.005)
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
