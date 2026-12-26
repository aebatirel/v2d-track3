from lib7x import *
import numpy as np

def along(r, spot, width, top, floor, d, by, az):
    """
    Moves a part (by its knob) along direction d by up to 'by' meters.
    Checks for resistance (end stop) using the TCP measured error.
    Using a more generous tolerance to avoid early stops due to lag or friction.
    """
    d_3d = np.r_[d, 0.0]

    def whole_way(plan):
        q, worst = plan.q_at, 0.0
        # Check reachability along the entire intended path
        for u in np.linspace(0, 1, 9):
            p, R = plan.tcp_for(np.asarray(spot) + d_3d * by * u)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    # Plan grasp: jaws close along the axis perpendicular to the movement
    # Try both possible azimuths for the grip
    held, why = pick(r, lambda attempt: plan_grasp(r, spot[:2], width, top, z=spot[2], floor=floor, ref=spot, 
                                                   az=[az, az + np.pi], check=whole_way,
                                                   first_ok=False, flip=attempt == 1),
                     retries=1, lift=0.0, back_up=0.05, track_max=None)
    if held is None:
        return why

    p0, R = r.tcp(), held.R()
    moved = by
    # Move in small steps to detect the end stop
    # Use a slightly larger threshold (12mm) to account for the robot's inertia/lag
    # especially since the box itself might shift slightly.
    step_size = 0.01
    for x in np.arange(step_size, abs(by) + 0.005, step_size) * np.sign(by):
        r.move_line(p0 + d_3d * x, R, 0.35)
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.012:
            moved = float((r.tcp_measured() - p0) @ d)
            break
    
    r.relax(R)
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved

def run(r, sk, **options):
    # Phase 1: Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        blocks = sc.all(kind='block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        # The box is the largest block.
        box = max(blocks, key=lambda b: b.length)
        # The pedestal is the other block (target block is hidden).
        pedestal = min(blocks, key=lambda b: b.length)
        
        # slide_dir: the long axis of the box pointing toward the knob end.
        # The lid slides out over the end where the knob is.
        slide_dir = np.sign(np.dot(knob.center - box.center, box.axis)) * box.axis
        az_grasp = np.arctan2(slide_dir[1], slide_dir[0]) + np.pi/2

    # Phase 2: Open the lid
    with step(r, 'open_lid') as s:
        # Grip the knob at its vertical middle
        spot = np.r_[knob.center, (knob.top + knob.base) / 2]
        width = 2 * knob.radius
        top = knob.top + 0.005
        floor = knob.base
        
        # Pull the lid out. The lid can move ~8cm.
        res = along(r, spot, width, top, floor, slide_dir, 0.10, az_grasp)
        if isinstance(res, str):
            return s.fail(res)
        moved_dist = res

    # Phase 3: Fetch the block and place on pedestal
    with step(r, 'pick_block') as s:
        # Need a fresh look to see the now-revealed block
        sc = see(r)
        blocks = sc.all(kind='block')
        if not blocks:
            return s.fail('perception')
        
        # Box is the largest, pedestal is slightly larger than target block.
        box_now = max(blocks, key=lambda b: b.length)
        others = [b for b in blocks if b.id != box_now.id]
        if len(others) < 2:
            # If we only see one other block, the target block might not be seen.
            return s.fail('perception')
        
        target_block = min(others, key=lambda b: b.length)
        pedestal_now = max(others, key=lambda b: b.length)
        
        # Place the block on the pedestal.
        dest = place_on(pedestal_now, target_block)
        
        # Use 'mid' grasp for stability when picking the block.
        held_block, why = pick_for(r, target_block, dest, at='mid')
        if held_block is None:
            return s.fail(why)
        
        why_put = put(r, held_block, dest)
        if why_put:
            return s.fail(why_put)

    # Phase 4: Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        knob_now = sc.find('knob')
        if knob_now is None:
            return s.fail('perception')
        
        spot_now = np.r_[knob_now.center, (knob_now.top + knob_now.base) / 2]
        width_now = 2 * knob_now.radius
        top_now = knob_now.top + 0.005
        floor_now = knob_now.base
        
        # Push the lid back (opposite of slide_dir).
        # We move slightly more than moved_dist to ensure it closes fully.
        res_close = along(r, spot_now, width_now, top_now, floor_now, slide_dir, -moved_dist - 0.01, az_grasp)
        if isinstance(res_close, str):
            return s.fail(res_close)

    return None
