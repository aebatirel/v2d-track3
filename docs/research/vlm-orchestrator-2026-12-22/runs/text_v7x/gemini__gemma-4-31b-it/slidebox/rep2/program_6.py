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
        # Check reachability across the entire intended linear motion
        for u in np.linspace(0, 1, 11):
            p, R = plan.tcp_for(np.asarray(spot) + d_3d * by * u)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    # Try both orientations for the jaws (perpendicular to slide direction)
    az_list = [az_val, az_val + np.pi]
    
    def find_plan(attempt):
        return plan_grasp(r, spot[:2], width, top, z=spot[2], floor=floor, ref=spot, 
                          az=az_list, check=whole_way, first_ok=False, flip=attempt == 1)

    # Use track_max=None for the lid knob as it's a sliding motion, not a lift
    held, why = pick(r, find_plan, retries=1, lift=0.0, back_up=0.05, track_max=None)
    if held is None:
        return why

    p0, R = r.tcp(), held.R()
    moved = 0.0
    
    # Move in smaller increments and use a more lenient threshold to allow for friction,
    # but detect the hard end-stop.
    step_size = 0.005 if by > 0 else -0.005
    for x in np.arange(step_size, by + (step_size if by > 0 else -step_size), step_size):
        r.move_line(p0 + d_3d * x, R, 0.3)
        # Friction can cause small lags; we look for a significant divergence indicating a hard stop.
        # 15mm is generally safe to distinguish from dry friction on this arm.
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.015:
            moved = float((r.tcp_measured() - p0) @ d_3d)
            break
    else:
        moved = by
    
    # Relax the arm to stop applying force before opening to prevent dragging the box.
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
        
        # Identify the box as the largest block in the scene
        blocks = sc.all(kind='block')
        if not blocks:
            return s.fail('perception')
        blocks.sort(key=lambda b: b.length * b.width, reverse=True)
        box = blocks[0]
        
        # Identify the pedestal as the other block
        pedestal = sc.find('block', exclude=[box])
        if pedestal is None:
            return s.fail('perception')
        
        # The lid slides out from the box center towards the knob.
        slide_dir = (knob.center - box.center)
        slide_dir /= np.linalg.norm(slide_dir)
        # Jaws must be perpendicular to the sliding direction to grasp the round knob.
        az_val = np.arctan2(slide_dir[1], slide_dir[0]) + np.pi/2

    # Phase 2: Open the lid
    with step(r, 'open_lid') as s:
        spot = np.r_[knob.center, (knob.top + knob.base) / 2]
        width = 2 * knob.radius
        top = knob.top + 0.005
        floor = knob.base
        
        # Open the lid. Target 10cm to ensure we reach the end-stop (typically 8cm).
        moved_open = along(r, spot, width, top, floor, slide_dir, 0.10, az_val)
        if isinstance(moved_open, str):
            return s.fail(moved_open)
        s.note(moved_open=moved_open)

    # Phase 3: Fetch the block from inside
    with step(r, 'pick_block') as s:
        sc = see(r)
        # The target block is the only other block besides box and pedestal.
        candidates = sc.all(kind='block', exclude=[box, pedestal])
        if not candidates:
            return s.fail('perception')
        
        # Sort by size to find the small block, as the lid might be seen as a block.
        candidates.sort(key=lambda b: b.length * b.width)
        block = candidates[0]
        
        # Target: place the block on top of the pedestal.
        dest = place_on(pedestal, block)
        
        # Use 'top' grasp to ensure we clear the box walls (~4.5cm).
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
        # Slide back the distance it was opened. Target slightly more to ensure closure.
        moved_closed = along(r, spot_now, width, top, floor, slide_dir, - (moved_open + 0.01), az_val)
        if isinstance(moved_closed, str):
            return s.fail(moved_closed)

    return None

