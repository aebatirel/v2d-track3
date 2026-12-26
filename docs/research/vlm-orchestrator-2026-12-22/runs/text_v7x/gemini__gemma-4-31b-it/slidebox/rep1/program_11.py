from lib7x import *
import numpy as np

def slide_lid(r, knob_part, d_open, dist, box_top):
    """
    Slides the lid by grasping the knob and moving it.
    d_open: unit xy vector of the opening direction.
    dist: target distance (positive to open, negative to close).
    """
    # Identify knob coordinates and dimensions
    if knob_part.kind == 'knob':
        spot_xy = knob_part.center
        spot_z = knob_part.top
        width = knob_part.width
        floor = spot_z - 0.02 
    elif knob_part.kind == 'lid' and hasattr(knob_part, 'knob'):
        k = knob_part.knob
        spot_xy = k.center
        spot_z = k.top
        width = k.radius * 2
        floor = k.base_top
    else:
        # Fallback if it's seen as something else
        spot_xy = knob_part.center
        spot_z = knob_part.top
        width = 0.02
        floor = spot_z - 0.02

    spot = np.r_[spot_xy, spot_z]
    d_vec = np.r_[d_open, 0.0]

    # Try different grasp heights to ensure we find a reachable one
    for z_off in [0.005, 0.010, 0.015]:
        z_grasp = spot_z - z_off
        # Jaws perpendicular to the sliding direction (cross the knob)
        az_grasp = np.arctan2(d_open[1], d_open[0]) + np.pi / 2

        def whole_way(plan):
            q, worst = plan.q_at, 0.0
            # Sample the path to check for reachability
            for u in np.linspace(0, 1, 15):
                p, R = plan.tcp_for(np.asarray(spot) + d_vec * dist * u)
                q, off, turned = r.ik(p, R, q)
                worst = max(worst, off + 0.02 * turned)
            return worst < 0.004, 50 * worst

        def find_grasp(attempt):
            # Try both possible jaw orientations
            az = [az_grasp, az_grasp + np.pi] if attempt == 0 else [az_grasp + np.pi, az_grasp]
            return plan_grasp(r, spot_xy, width, spot_z + 0.005, z=z_grasp, floor=floor, ref=spot, az=az, check=whole_way, first_ok=False)

        held, why = pick(r, find_grasp, retries=1, lift=0.0, track_max=None)
        if held is not None:
            p0, R = r.tcp(), held.R()
            moved = 0.0
            # Use small increments to minimize box movement and detect end-stop
            step_size = 0.003
            total_steps = int(abs(dist) / step_size)
            
            for i in range(1, total_steps + 1):
                x = i * step_size * np.sign(dist)
                # Slow move to avoid dragging the box
                ok, off = r.move_line(p0 + d_vec * x, R, 0.1)
                if not ok:
                    break
                # Detect end-stop via TCP lag (critical for not moving the box)
                if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.007:
                    moved = float((r.tcp_measured() - p0) @ d_vec)
                    break
                moved = x
            
            # Soft release to avoid jerking the box
            r.relax(R)
            r.open(held.plan.gap_open)
            r.lift(0.05, R, 0.8)
            r.home()
            return moved
            
    return 'unreachable'

def run(r, sk, **options):
    # Phase 1: Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        # Box is usually a block or tray; look for the largest one
        box = sc.find('block')
        if box is None:
            box = sc.find('tray')
        
        pedestal = sc.find('block', exclude=[box])
        knob = sc.find('knob')
        
        if box is None or pedestal is None or knob is None:
            return s.fail('perception')
        
        # Determine the slide axis: the box's long axis that points toward the knob
        if box.axis is not None:
            d_open = box.axis * np.sign(np.dot(box.axis, knob.center - box.center))
        else:
            d_open = knob.center - box.center
            d_open /= np.linalg.norm(d_open)
            
        box_top = box.top

    # Phase 2: Open the Lid
    with step(r, 'open_lid') as s:
        # Open to a target distance (approx 8cm)
        res = slide_lid(r, knob, d_open, 0.085, box_top)
        if isinstance(res, str):
            return s.fail(res)
        actual_open = res
        s.note(moved=res)

    # Phase 3: Fetch the Block
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # Look for the small block inside the box. 
        # It might be seen as a block or another kind (e.g. cup) due to size.
        target_block = None
        
        # Strategy: find the smallest part that is not the box, pedestal or lid and is near the box.
        lid = sc.find('lid')
        candidates = sc.all(exclude=[box, pedestal, lid])
        if candidates:
            # The target block is the one nearest the box center
            target_block = min(candidates, key=lambda p: np.linalg.norm(p.center - box.center))
        
        if target_block is None:
            return s.fail('perception')
        
        # Place on the pedestal. a reference point (underside) goes to base.top
        dest = place_on(pedestal, target_block)
        
        # Use a high grasp ('top') to clear the box walls during extraction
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
            knob_part = sc.find('lid')
            if knob_part is None:
                return s.fail('perception')
            
        # Slide back the amount it was opened to ensure it closes
        res = slide_lid(r, knob_part, d_open, -actual_open - 0.005, box_top)
        if isinstance(res, str):
            return s.fail(res)
        s.note(moved=res)

    return None

