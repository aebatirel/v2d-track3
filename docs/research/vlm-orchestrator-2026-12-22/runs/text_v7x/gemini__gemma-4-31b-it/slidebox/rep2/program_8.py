from lib7x import *
import numpy as np

def along(r, spot, width, top, floor, d, by, az_val):
    """
    Grips a part at `spot` (xyz), moves it by `by` m along unit vector d (xy), 
    and lets go. Returns the actual distance moved or a Why label.
    """
    d_3d = np.r_[d, 0.0]

    def whole_way(plan):
        q, worst = plan.q_at, 0.0
        # Check reachability across the intended linear motion
        for u in np.linspace(0, 1, 11):
            p, R = plan.tcp_for(np.asarray(spot) + d_3d * by * u)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    # Jaws perpendicular to slide direction to grasp the round knob
    az_list = [az_val, az_val + np.pi]
    
    def find_plan(attempt):
        return plan_grasp(r, spot[:2], width, top, z=spot[2], floor=floor, ref=spot, 
                          az=az_list, check=whole_way, first_ok=False, flip=attempt == 1)

    # track_max=None for sliding motion; lift=0 to avoid pulling the lid up
    held, why = pick(r, find_plan, retries=1, lift=0.0, back_up=0.05, track_max=None)
    if held is None:
        return why

    p0, R = r.tcp(), held.R()
    moved = 0.0
    
    # Move in increments to detect the end-stop via lag.
    # We skip the first 2 steps to allow for initial movement lag/stiction.
    step_size = 0.01 if by > 0 else -0.01
    for i, x in enumerate(np.arange(step_size, by + (step_size if by > 0 else -step_size), step_size)):
        r.move_line(p0 + d_3d * x, R, 0.3)
        if i > 2:
            # Higher threshold to ignore typical noise, but detect a hard stop.
            if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.04:
                moved = float((r.tcp_measured() - p0) @ d_3d)
                break
    else:
        moved = by
    
    # Stop applying force and open gripper before lifting to avoid dragging the box.
    r.relax(R)
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved

def run(r, sk, **options):
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # Box is the largest block.
        blocks = sc.all(kind='block')
        if not blocks:
            return s.fail('perception')
        blocks.sort(key=lambda b: b.length * b.width, reverse=True)
        box = blocks[0]
        
        # Pedestal is the other block.
        pedestal = sc.find('block', exclude=[box])
        if pedestal is None:
            return s.fail('perception')
        
        # The lid slides out from the box centre towards the knob.
        slide_dir = (knob.center - box.center)
        slide_dir /= np.linalg.norm(slide_dir)
        # Jaws must be perpendicular to the sliding direction.
        az_val = np.arctan2(slide_dir[1], slide_dir[0]) + np.pi/2

    # Phase 2: Open the lid
    with step(r, 'open_lid') as s:
        # Grasp the knob at mid-height
        spot = np.r_[knob.center, (knob.top + knob.base) / 2]
        width = 2 * knob.radius
        top = knob.top + 0.005
        floor = knob.base
        
        # Target distance 10cm to ensure we hit the end-stop (typically ~8cm).
        moved_open = along(r, spot, width, top, floor, slide_dir, 0.10, az_val)
        if isinstance(moved_open, str):
            return s.fail(moved_open)
        s.note(moved_open=moved_open)

    # Phase 3: Fetch the block from inside
    with step(r, 'pick_block') as s:
        sc = see(r)
        # The block is the only small block visible now. 
        # We first try to find it as a 'block', but if that fails, we find any part 
        # that isn't the box, pedestal, or lid.
        candidates = sc.all(kind='block', exclude=[box, pedestal])
        if not candidates:
            # Search for anything that isn't the box, pedestal, or lid.
            lid = sc.find('lid')
            exclude_list = [box, pedestal]
            if lid: exclude_list.append(lid)
            candidates = sc.all(exclude=exclude_list)
        
        if not candidates:
            return s.fail('perception')
        
        # The block is the smallest of the remaining parts.
        candidates.sort(key=lambda b: getattr(b, 'length', 0) * getattr(b, 'width', 0))
        block = candidates[0]
        
        # Place the block on top of the pedestal.
        dest = place_on(pedestal, block)
        
        # Use 'top' grasp to clear the box walls (~4.5cm).
        held, why = pick_for(r, block, dest, at='top')
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    # Phase 4: Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        knob_now = sc.find('knob')
        if knob_now is None:
            return s.fail('perception')
        
        spot_now = np.r_[knob_now.center, (knob_now.top + knob_now.base) / 2]
        # Slide back the distance it was opened plus a small margin to ensure it's closed.
        # We use a negative distance along the same slide_dir.
        moved_closed = along(r, spot_now, width, top, floor, slide_dir, - (moved_open + 0.01), az_val)
        if isinstance(moved_closed, str):
            return s.fail(moved_closed)

    return None
