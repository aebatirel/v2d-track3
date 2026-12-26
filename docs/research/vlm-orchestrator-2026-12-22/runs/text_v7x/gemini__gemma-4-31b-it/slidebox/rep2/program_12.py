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

    az_list = [az_val, az_val + np.pi]
    
    def find_plan(attempt):
        return plan_grasp(r, spot[:2], width, top, z=spot[2], floor=floor, ref=spot, 
                          az=az_list, check=whole_way, first_ok=False, flip=attempt == 1)

    held, why = pick(r, find_plan, retries=1, lift=0.0, back_up=0.05, track_max=None)
    if held is None:
        return why

    p0, R = r.tcp(), held.R()
    moved = 0.0
    
    # Move in increments to detect the end-stop via lag.
    # Reduced speed (0.15 instead of 0.3) to minimize box movement.
    step_size = 0.005 if by > 0 else -0.005
    steps = np.arange(step_size, by + (step_size if by > 0 else -step_size), step_size)
    
    for i, x in enumerate(steps):
        r.move_line(p0 + d_3d * x, R, 0.15)
        # Stop if the lag exceeds 15mm. Dry friction can cause lag, 
        # but a hard end-stop creates a more significant spike.
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.015:
            moved = float((r.tcp_measured() - p0) @ d_3d)
            break
    else:
        moved = by
    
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
        
        blocks = sc.all(kind='block')
        if not blocks:
            return s.fail('perception')
        
        # Sort blocks by size (area) to identify Box and Pedestal.
        # Box is the largest, Block is the smallest.
        blocks.sort(key=lambda b: b.length * b.width, reverse=True)
        box = blocks[0]
        
        # Find pedestal: it should be the other large-ish block.
        pedestal = None
        for b in blocks[1:]:
            if b.length < 0.05: # Pedestal is small (~3.5cm), block is smaller (~2cm)
                # We'll check for the actual block later, for now identify the pedestal.
                # In most scenes, there are only 3 blocks (Box, Pedestal, Block).
                pass
        
        # Simple heuristic: Box is index 0, Pedestal is usually the 2nd largest.
        if len(blocks) >= 2:
            pedestal = blocks[1]
        else:
            return s.fail('perception')
        
        # Lid slides along the box's long side towards the knob.
        slide_dir = (knob.center - box.center)
        slide_dir /= np.linalg.norm(slide_dir)
        # Jaws should be square to the slide direction.
        az_val = np.arctan2(slide_dir[1], slide_dir[0]) + np.pi/2

    # Phase 2: Open the lid
    with step(r, 'open_lid') as s:
        spot = np.r_[knob.center, (knob.top + knob.base) / 2]
        width = 2 * knob.radius
        top = knob.top + 0.005
        floor = knob.base
        
        # Move 10cm to ensure we hit the end-stop (~8cm).
        moved_open = along(r, spot, width, top, floor, slide_dir, 0.10, az_val)
        if isinstance(moved_open, str):
            return s.fail(moved_open)
        s.note(moved_open=moved_open)

    # Phase 3: Fetch the block from inside
    with step(r, 'pick_block') as s:
        sc = see(r)
        # Recalibrate objects. Box might be seen as a tray now.
        box_now = sc.find('tray')
        if box_now is None:
            all_blocks = sc.all(kind='block')
            all_blocks.sort(key=lambda b: b.length * b.width, reverse=True)
            box_now = all_blocks[0] if all_blocks else None
            
        # Pedestal is the block that is NOT the box and NOT the target block.
        # The target block is the smallest.
        all_blocks_now = sc.all(kind='block')
        all_blocks_now.sort(key=lambda b: b.length * b.width)
        
        if not all_blocks_now:
            return s.fail('perception')
            
        target_block = all_blocks_now[0] # Smallest block
        
        # Identify pedestal as the block that isn't the target or the box.
        pedestal_now = None
        for b in all_blocks_now:
            if b != target_block and b != box_now:
                pedestal_now = b
                break
        
        if target_block is None or pedestal_now is None:
            return s.fail('perception')
        
        dest = place_on(pedestal_now, target_block)
        
        # Use 'top' grasp to avoid colliding with the box walls.
        held, why = pick_for(r, target_block, dest, at='top')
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
        # Slide back the distance it was opened plus a small margin to ensure closure.
        moved_closed = along(r, spot_now, width, top, floor, slide_dir, - (moved_open + 0.01), az_val)
        if isinstance(moved_closed, str):
            return s.fail(moved_closed)

    return None

