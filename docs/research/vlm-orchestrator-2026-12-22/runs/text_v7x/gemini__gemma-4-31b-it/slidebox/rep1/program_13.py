from lib7x import *
import numpy as np

def along(r, spot, width, top, floor, d, by, az):
    """
    Grip what stands at `spot` (xyz), move it by `by` m along the unit vector d (xy), 
    let go and leave. Returns the m moved, or a Why.
    """
    d_3d = np.r_[d, 0.0]

    def whole_way(plan):
        q, worst = plan.q_at, 0.0
        # We check the path in small increments to ensure reachability
        for u in np.linspace(0, 1, 11):
            p, R = plan.tcp_for(np.asarray(spot) + d_3d * by * u)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    # The knob is small and round; try a few grasp heights and azimuths
    # az is the closing direction (jaws' axis)
    held, why = pick(r, lambda attempt: plan_grasp(
        r, spot[:2], width, top, z=spot[2] - 0.005, floor=floor, ref=spot, 
        az=[az, az + np.pi] if attempt == 0 else [az + np.pi, az], 
        check=whole_way, first_ok=False, flip=attempt == 1
    ), retries=1, lift=0.0, track_max=None)
    
    if held is None:
        return why
        
    p0, R = r.tcp(), held.R()
    moved = 0.0
    # Move in small steps to detect end-stop and avoid dragging the box
    step_size = 0.005
    total_steps = int(abs(by) / step_size)
    
    for i in range(1, total_steps + 1):
        x = i * step_size * np.sign(by)
        ok, off = r.move_line(p0 + d_3d * x, R, 0.1)
        if not ok:
            break
        # Detect end-stop: TCP measured position lags behind commanded position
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
    # Phase 1: Perception
    with step(r, 'look') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The box is the part the knob is on, or the largest block/tray
        box = knob.on
        if box is None:
            # Fallback: largest block or tray
            all_blocks = sc.all(kind='block') + sc.all(kind='tray')
            if not all_blocks:
                return s.fail('perception')
            box = max(all_blocks, key=lambda b: b.length)
            
        # The pedestal is the other block that isn't the box
        pedestal = sc.find('block', exclude=[box])
        if pedestal is None:
            return s.fail('perception')
            
        # Determine slide direction along the long axis, towards the knob's end
        if box.axis is not None:
            d_open = box.axis * np.sign(np.dot(box.axis, knob.center - box.center))
        else:
            # Fallback: vector from box center to knob
            vec = knob.center - box.center
            d_open = vec / np.linalg.norm(vec)
            
        box_top = box.top

    # Phase 2: Open the Lid
    with step(r, 'open_lid') as s:
        # The jaws should close square to the sliding direction
        az_grasp = np.arctan2(d_open[1], d_open[0]) + np.pi / 2
        # Target open distance ~8.5cm
        actual_open = along(r, spot=np.r_[knob.center, knob.top], width=knob.width, 
                            top=knob.top + 0.005, floor=box_top, d=d_open, 
                            by=0.085, az=az_grasp)
        if isinstance(actual_open, str):
            return s.fail(actual_open)
        s.note(moved=actual_open)

    # Phase 3: Fetch the Block
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # Look for the small block inside the box
        # Exclude known parts to avoid misidentifying the box or pedestal
        exclude_list = [box, pedestal]
        lid = sc.find('lid')
        if lid: exclude_list.append(lid)
        
        block = sc.find('block', exclude=exclude_list)
        if block is None:
            # Fallback: find any unidentified part near the box center
            candidates = sc.all(exclude=exclude_list)
            if not candidates:
                return s.fail('perception')
            block = min(candidates, key=lambda p: np.linalg.norm(p.center - box.center))
        
        # Goal: stand the block on the pedestal
        dest = place_on(pedestal, block)
        
        # Pick from top to avoid hitting box walls
        held, why = pick_for(r, block, dest, at='top')
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Close the Lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the knob again
        knob_now = sc.find('knob')
        if knob_now is None:
            # Lid might be seen as a 'lid' part now
            lid_part = sc.find('lid')
            if lid_part and lid_part.knob:
                knob_now = lid_part.knob
            else:
                return s.fail('perception')
        
        # Slide back the distance it was opened, plus a small margin to ensure it is closed
        res = along(r, spot=np.r_[knob_now.center, knob_now.top], width=knob_now.width, 
                    top=knob_now.top + 0.005, floor=box_top, d=d_open, 
                    by=-actual_open - 0.005, az=az_grasp)
        if isinstance(res, str):
            return s.fail(res)
        s.note(moved=res)

    return None
