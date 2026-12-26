from lib7x import *
import numpy as np

def slide_lid(r, knob_part, d, dist, box_top):
    """
    Slides the lid by grasping the knob and moving it.
    d: unit xy vector of the sliding direction.
    dist: target distance (positive to open, negative to close).
    """
    # Extract knob data
    if knob_part.kind == 'lid':
        knob_rec = knob_part.knob
        spot_xy = knob_rec.center
        spot_z = knob_rec.top
        width = knob_rec.radius * 2
        floor = knob_rec.base_top
    else:
        spot_xy = knob_part.center
        spot_z = knob_part.top
        width = knob_part.length
        floor = spot_z - 0.02  # Approximate

    spot = np.r_[spot_xy, spot_z]
    z_grasp = spot_z - 0.005 
    
    # Jaws perpendicular to the slide direction
    az_grasp = np.arctan2(d[1], d[0]) + np.pi / 2
    d_vec = np.r_[d, 0.0]

    def whole_way(plan):
        # Check reachability for the whole sliding path
        q, worst = plan.q_at, 0.0
        # Sample points along the motion
        for u in np.linspace(0, 1, 10):
            p, R = plan.tcp_for(np.asarray(spot) + d_vec * dist * u)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    def find_grasp(attempt):
        # Try different azimuths for the grasp if the first one fails
        # attempt 0: primary, attempt 1: opposite
        az = [az_grasp, az_grasp + np.pi] if attempt == 0 else [az_grasp + np.pi, az_grasp]
        return plan_grasp(r, spot_xy, width, spot_z + 0.005, z=z_grasp, floor=floor, ref=spot, az=az, check=whole_way, first_ok=False)

    with step(r, 'pick_knob') as s:
        held, why = pick(r, find_grasp, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)

    p0, R = r.tcp(), held.R()
    moved = 0.0
    step_size = 0.005
    total_steps = int(abs(dist) / step_size)
    
    # Slide in increments to detect end-stop via TCP lag
    for i in range(1, total_steps + 1):
        x = i * step_size * np.sign(dist)
        ok, off = r.move_line(p0 + d_vec * x, R, 0.1)
        if not ok:
            break
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.010:
            moved = float((r.tcp_measured() - p0) @ d_vec)
            break
        moved = x

    r.relax(R)
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved

def run(r, sk, **options):
    # Phase 1: Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        box = sc.find('block') # Largest block is usually the box
        pedestal = sc.find('block', exclude=[box])
        knob = sc.find('knob')
        
        if box is None or pedestal is None or knob is None:
            return s.fail('perception')
        
        # Sliding direction: along box axis, pointing towards knob
        axis = box.axis
        d_open = axis * np.sign((knob.center - box.center) @ axis)
        box_top = box.top

    # Phase 2: Open the Lid
    with step(r, 'open_lid') as s:
        # The lid opens about 8cm
        res = slide_lid(r, knob, d_open, 0.09, box_top)
        if isinstance(res, str):
            return s.fail(res)
        s.note(moved=res)

    # Phase 3: Fetch the Block
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # Find the object inside the box. It might be misidentified as a 'cup' or 'block'.
        target_block = None
        for p in sc.parts:
            if p == box or p == pedestal or p.kind == 'lid':
                continue
            # Small object near the center of the box
            if p.length < 0.05 and np.linalg.norm(p.center - box.center) < 0.10:
                target_block = p
                break
        
        if target_block is None:
            return s.fail('perception')
        
        # Place block on pedestal.
        dest = place_on(pedestal, target_block)
        
        # Use 'top' grasp to clear box walls.
        held, why = pick_for(r, target_block, dest, at='top')
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Close the Lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        knob_part = sc.find('knob')
        if knob_part is None:
            knob_part = sc.find('lid') # Fallback if knob merged with lid
            
        if knob_part is None:
            return s.fail('perception')
            
        # Slide back to close (dist is negative)
        res = slide_lid(r, knob_part, d_open, -0.10, box_top)
        if isinstance(res, str):
            return s.fail(res)
        s.note(moved=res)

    return None
