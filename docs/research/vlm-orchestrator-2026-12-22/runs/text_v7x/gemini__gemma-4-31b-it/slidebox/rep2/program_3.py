from lib7x import *
import numpy as np

def along(r, spot, width, top, floor, d, by, az_val):
    """
    Grips a part at `spot` (xyz), moves it by `by` m along unit vector d (xy), 
    and lets go. Returns the actual distance moved or a Why label.
    Based on the library example for a drawer.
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
    
    # We use a helper function for 'pick' as required by the API
    def find_plan(attempt):
        # Try to find a grasp that is valid for the whole path
        return plan_grasp(r, spot[:2], width, top, z=spot[2], floor=floor, ref=spot, 
                          az=az_list, check=whole_way, first_ok=False, flip=attempt == 1)

    held, why = pick(r, find_plan, retries=1, lift=0.0, back_up=0.05, track_max=None)
    if held is None:
        return why

    p0, R = r.tcp(), held.R()
    moved = by
    
    # Move in small increments (1cm) to detect end-stops (resistance)
    step_size = 0.01 if by > 0 else -0.01
    for x in np.arange(step_size, abs(by) + 0.005, 0.01) * np.sign(by):
        r.move_line(p0 + d_3d * x, R, 0.35)
        # If the measured TCP deviates, we've hit the end stop
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.006:
            moved = float((r.tcp_measured() - p0) @ d_3d)
            break
    
    # Relax effort before opening to avoid pulling the box
    r.relax(R)
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved

def run(r, sk, **options):
    # Phase 1: Perception and Setup
    with step(r, 'perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The knob is on the lid, which is on the box
        box = sc.get(knob.on)
        if box is None:
            # Sometimes the lid/box are merged as one 'block'
            box = sc.find('block', exclude=[knob])
            if box is None:
                return s.fail('perception')
        
        # The pedestal is the other block
        pedestal = sc.find('block', exclude=[box, knob])
        if pedestal is None:
            return s.fail('perception')
        
        # Calculate slide direction: from box center towards the knob
        # The lid slides along the box's long axis
        slide_dir = np.sign(np.dot(knob.center - box.center, box.axis)) * box.axis
        # The jaws must be square to the slide direction
        az_val = np.arctan2(slide_dir[1], slide_dir[0]) + np.pi/2

    # Phase 2: Open the lid
    with step(r, 'open_lid') as s:
        # Grasp the knob centrally
        spot = np.r_[knob.center, (knob.top + knob.base) / 2]
        width = 2 * knob.radius
        top = knob.top + 0.005
        floor = knob.base
        
        # target 9cm to ensure it hits the stop (range is 7.8-8.6cm)
        moved_open = along(r, spot, width, top, floor, slide_dir, 0.09, az_val)
        if isinstance(moved_open, str):
            return s.fail(moved_open)

    # Phase 3: Fetch the block from inside
    with step(r, 'pick_block') as s:
        # Look again now that the block is exposed
        sc = see(r)
        # The block inside is the one that isn't the box or pedestal
        # We look for a small block
        block = sc.find('block', exclude=[box, pedestal])
        if block is None:
            # It might be seen as a 'block' or 'cylinder' depending on size/shape
            block = sc.find(exclude=[box, pedestal])
            if block is None:
                return s.fail('perception')
        
        # Target: the block stands on the pedestal
        dest = place_on(pedestal, block)
        
        # Use 'top' grasp to clear the box walls (walls are ~4.5cm, block is ~3.2cm)
        # Pick_for will search for a reachable grasp for the destination
        held, why = pick_for(r, block, dest, at='top')
        if held is None:
            return s.fail(why)
        
        why_put = put(r, held, dest)
        if why_put:
            return s.fail(why_put)

    # Phase 4: Close the lid
    with step(r, 'close_lid') as s:
        # Recalibrate knob position
        sc = see(r)
        knob_now = sc.find('knob')
        if knob_now is None:
            return s.fail('perception')
        
        spot_now = np.r_[knob_now.center, (knob_now.top + knob_now.base) / 2]
        # Slide back the distance we actually moved it to close it fully
        moved_closed = along(r, spot_now, width, top, floor, slide_dir, -moved_open, az_val)
        if isinstance(moved_closed, str):
            return s.fail(moved_closed)

    return None

