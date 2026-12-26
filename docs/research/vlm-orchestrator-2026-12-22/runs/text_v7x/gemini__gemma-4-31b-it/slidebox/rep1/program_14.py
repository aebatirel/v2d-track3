from lib7x import *
import numpy as np

def along(r, knob_part, d_open, by, box_top):
    """
    Slide the lid by its knob along direction d_open by 'by' meters.
    Returns the actual distance moved, or a Why.
    """
    d_3d = np.r_[d_open, 0.0]
    
    # The knob might be a Part (with .width) or a Record (with .radius)
    width = getattr(knob_part, 'width', knob_part.radius * 2 if hasattr(knob_part, 'radius') else 0.02)
    top = getattr(knob_part, 'top', 0.06)
    spot = np.r_[knob_part.center, top]
    
    # Try to find a grasp that works for the entire motion
    def whole_way(plan):
        q, worst = plan.q_at, 0.0
        for u in np.linspace(0, 1, 11):
            p, R = plan.tcp_for(np.asarray(spot) + d_3d * by * u)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    # Determine azimuth: jaws close square to the sliding direction
    az_grasp = np.arctan2(d_open[1], d_open[0]) + np.pi / 2
    
    held, why = pick(r, lambda attempt: plan_grasp(
        r, spot[:2], width, top + 0.005, z=top, floor=box_top, ref=spot, 
        az=[az_grasp, az_grasp + np.pi] if attempt == 0 else [az_grasp + np.pi, az_grasp], 
        check=whole_way, first_ok=False, flip=attempt == 1
    ), retries=1, lift=0.0, track_max=None)
    
    if held is None:
        return why
        
    p0, R = r.tcp(), held.R()
    moved = 0.0
    step_size = 0.005
    total_steps = int(abs(by) / step_size)
    
    for i in range(1, total_steps + 1):
        x = i * step_size * np.sign(by)
        # Use move_line and check if the robot actually reached the goal
        ok, off = r.move_line(p0 + d_3d * x, R, 0.2)
        if not ok:
            # If unreachable, stop here and calculate actual move
            break
        
        # Detect end-stop: measured position lags behind commanded
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.006:
            break
        moved = x
        
    # Use measured position for the final distance
    actual_moved = float((r.tcp_measured() - p0) @ d_open)
    
    r.relax(R)
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return actual_moved

def run(r, sk, **options):
    # Phase 1: Perception
    with step(r, 'look') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The box is usually the part the knob is on
        box = knob.on
        if box is None:
            all_blocks = sc.all(kind='block') + sc.all(kind='tray')
            if not all_blocks:
                return s.fail('perception')
            box = max(all_blocks, key=lambda b: b.length)
            
        pedestal = sc.find('block', exclude=[box])
        if pedestal is None:
            return s.fail('perception')
            
        # Define sliding direction (along long axis, toward knob)
        if box.axis is not None:
            d_open = box.axis * np.sign(np.dot(box.axis, knob.center - box.center))
        else:
            vec = knob.center - box.center
            d_open = vec / np.linalg.norm(vec)
        
        box_top = box.top

    # Phase 2: Open the Lid
    with step(r, 'open_lid') as s:
        # Slide out ~8.5cm
        actual_open = along(r, knob, d_open, 0.085, box_top)
        if isinstance(actual_open, str):
            return s.fail(actual_open)
        s.note(moved=actual_open)

    # Phase 3: Fetch the Block
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # Exclude box, pedestal, and the lid (which is now seen)
        lid = sc.find('lid')
        exclude_list = [box, pedestal]
        if lid: exclude_list.append(lid)
        
        # Try to find the block by kind, then by elimination, then by distance
        block = sc.find('block', exclude=exclude_list)
        if block is None:
            candidates = sc.all(exclude=exclude_list)
            if not candidates:
                # Last resort: any part that isn't our knowns
                candidates = sc.all(exclude=[box, pedestal, lid] if lid else [box, pedestal])
                if not candidates:
                    return s.fail('perception')
            block = min(candidates, key=lambda p: np.linalg.norm(p.center - box.center))
        
        # Goal: stand the block on the pedestal
        dest = place_on(pedestal, block)
        
        # Pick the block from its middle (default at='mid') for stability
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Close the Lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        knob_now = sc.find('knob')
        if knob_now is None:
            lid_part = sc.find('lid')
            if lid_part and lid_part.knob:
                knob_now = lid_part.knob
            else:
                return s.fail('perception')
        
        # Slide back the distance it was opened
        res = along(r, knob_now, d_open, -actual_open - 0.005, box_top)
        if isinstance(res, str):
            return s.fail(res)
        s.note(moved=res)

    return None
