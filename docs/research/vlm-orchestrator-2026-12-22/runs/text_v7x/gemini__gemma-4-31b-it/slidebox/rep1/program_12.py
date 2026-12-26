from lib7x import *
import numpy as np

def slide_lid(r, knob_part, d_open, dist, box_top):
    """
    Slides the lid by grasping the knob and moving it.
    d_open: unit xy vector of the opening direction.
    dist: target distance (positive to open, negative to close).
    """
    # Identify knob properties
    if knob_part.kind == 'knob':
        spot_xy = knob_part.center
        spot_z = knob_part.top
        width = knob_part.width
        floor = knob_part.top - 0.02
    elif hasattr(knob_part, 'knob'): # It's a lid
        k = knob_part.knob
        spot_xy = k.center
        spot_z = k.top
        width = k.radius * 2
        floor = k.base_top
    else:
        spot_xy = knob_part.center
        spot_z = knob_part.top
        width = 0.02
        floor = spot_z - 0.02

    spot = np.r_[spot_xy, spot_z]
    d_vec = np.r_[d_open, 0.0]
    
    # Search for a reachable grasp for the whole sliding path
    # The jaws should be perpendicular to the sliding direction
    az_grasp = np.arctan2(d_open[1], d_open[0]) + np.pi / 2
    
    def whole_way(plan):
        q, worst = plan.q_at, 0.0
        for u in np.linspace(0, 1, 12):
            p, R = plan.tcp_for(np.asarray(spot) + d_vec * dist * u)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    # Try a few grasp heights
    for z_grasp in [spot_z - 0.005, spot_z - 0.010]:
        def find_grasp(attempt):
            az = [az_grasp, az_grasp + np.pi] if attempt == 0 else [az_grasp + np.pi, az_grasp]
            return plan_grasp(r, spot_xy, width, spot_z + 0.005, z=z_grasp, floor=floor, ref=spot, az=az, check=whole_way)

        held, why = pick(r, find_grasp, retries=1, lift=0.0, track_max=None)
        if held is not None:
            p0, R = r.tcp(), held.R()
            moved = 0.0
            # Slow movement in small increments to avoid dragging the box
            step_size = 0.004
            total_steps = int(abs(dist) / step_size)
            
            for i in range(1, total_steps + 1):
                x = i * step_size * np.sign(dist)
                # Low speed move
                ok, off = r.move_line(p0 + d_vec * x, R, 0.15)
                if not ok:
                    break
                # Detect end-stop via TCP lag
                if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.007:
                    moved = float((r.tcp_measured() - p0) @ d_vec)
                    break
                moved = x
            
            r.relax(R)
            r.open(held.plan.gap_open)
            r.lift(0.05, R, 0.8)
            r.home()
            return moved
            
    return 'unreachable'

def run(r, sk, **options):
    # Phase 1: Perception
    with step(r, 'look') as s:
        sc = see(r)
        # The box is the largest block, pedestal is medium, block is small.
        blocks = sc.all(kind='block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Sort by size to distinguish box, pedestal, and potentially the hidden block
        sorted_blocks = sorted(blocks, key=lambda b: b.length, reverse=True)
        box = sorted_blocks[0]
        pedestal = sorted_blocks[1]
        knob = sc.find('knob')
        
        if box is None or pedestal is None or knob is None:
            return s.fail('perception')
        
        # Slide direction: Along box's long axis, towards the knob
        if box.axis is not None:
            d_open = box.axis * np.sign(np.dot(box.axis, knob.center - box.center))
        else:
            d_open = knob.center - box.center
            d_open /= np.linalg.norm(d_open)
        
        box_top = box.top

    # Phase 2: Open the Lid
    with step(r, 'open_lid') as s:
        # Open about 8.5cm to ensure block is accessible
        actual_open = slide_lid(r, knob, d_open, 0.085, box_top)
        if isinstance(actual_open, str):
            return s.fail(actual_open)
        s.note(moved=actual_open)

    # Phase 3: Fetch the Block
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # The target block is now visible inside the box
        # It should be a block, smaller than the pedestal, near the box center
        candidates = sc.all(kind='block', exclude=[box, pedestal])
        if not candidates:
            # Sometimes it's not identified as a block; take the smallest thing near box center
            candidates = sc.all(exclude=[box, pedestal, sc.find('lid')])
            if not candidates:
                return s.fail('perception')
        
        target_block = min(candidates, key=lambda p: np.linalg.norm(p.center - box.center))
        
        # Place on the pedestal
        dest = place_on(pedestal, target_block)
        
        # Use 'top' to ensure we clear the box walls during extraction
        held, why = pick_for(r, target_block, dest, at='top')
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Phase 4: Close the Lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the knob again (might be seen as part of 'lid' now)
        knob_part = sc.find('knob')
        if knob_part is None:
            knob_part = sc.find('lid')
            if knob_part is None:
                return s.fail('perception')
        
        # Slide back the amount it was opened, plus a small margin to ensure it's closed
        res = slide_lid(r, knob_part, d_open, -actual_open - 0.005, box_top)
        if isinstance(res, str):
            return s.fail(res)
        s.note(moved=res)

    return None
