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
        floor = spot_z - 0.02 # Estimated knob height
    elif knob_part.kind == 'lid' and hasattr(knob_part, 'knob'):
        k = knob_part.knob
        spot_xy = k.center
        spot_z = k.top
        width = k.radius * 2
        floor = k.base_top
    else:
        # If we only have a lid part, try to use its center and a guessed height
        spot_xy = knob_part.center
        spot_z = knob_part.top
        width = 0.02
        floor = spot_z - 0.02

    spot = np.r_[spot_xy, spot_z]
    d_vec = np.r_[d_open, 0.0]

    # Try several grasp heights and azimuths to ensure reachability
    for z_off in [0.002, 0.008, 0.015]:
        z_grasp = spot_z - z_off
        # Jaws perpendicular to the sliding direction to avoid pushing the lid
        az_grasp = np.arctan2(d_open[1], d_open[0]) + np.pi / 2

        def whole_way(plan):
            q, worst = plan.q_at, 0.0
            # Check path for the entire movement
            for u in np.linspace(0, 1, 12):
                p, R = plan.tcp_for(np.asarray(spot) + d_vec * dist * u)
                q, off, turned = r.ik(p, R, q)
                worst = max(worst, off + 0.02 * turned)
            return worst < 0.004, 50 * worst

        def find_grasp(attempt):
            # Try both sides of the knob
            az = [az_grasp, az_grasp + np.pi] if attempt == 0 else [az_grasp + np.pi, az_grasp]
            return plan_grasp(r, spot_xy, width, spot_z + 0.005, z=z_grasp, floor=floor, ref=spot, az=az, check=whole_way, first_ok=False)

        held, why = pick(r, find_grasp, retries=1, lift=0.0, track_max=None)
        if held is not None:
            p0, R = r.tcp(), held.R()
            moved = 0.0
            step_size = 0.004
            total_steps = int(abs(dist) / step_size)
            
            for i in range(1, total_steps + 1):
                x = i * step_size * np.sign(dist)
                ok, off = r.move_line(p0 + d_vec * x, R, 0.15)
                if not ok:
                    break
                # Detect end-stop via TCP lag
                if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.008:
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
    # Phase 1: Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        # The box is typically the largest block or tray
        box = sc.find('block')
        if box is None:
            box = sc.find('tray')
        
        # Pedestal is another block
        pedestal = sc.find('block', exclude=[box])
        knob = sc.find('knob')
        
        if box is None or pedestal is None or knob is None:
            return s.fail('perception')
        
        # Sliding direction: from box center towards the knob
        d_open = knob.center - box.center
        d_open /= np.linalg.norm(d_open)
        box_top = box.top

    # Phase 2: Open the Lid
    with step(r, 'open_lid') as s:
        # Open by target distance (max ~8.6cm)
        res = slide_lid(r, knob, d_open, 0.09, box_top)
        if isinstance(res, str):
            return s.fail(res)
        actual_open = res
        s.note(moved=res)

    # Phase 3: Fetch the Block
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # Target block is the one that is not the box and not the pedestal
        target_block = None
        # We look for blocks that are small and inside/near the box center
        potential_blocks = sc.all(kind='block', exclude=[box, pedestal])
        if not potential_blocks:
            # Sometimes the box is seen as a 'tray' or 'rack'
            potential_blocks = sc.all(kind='block', exclude=[pedestal])
            # If the box is still in the list, filter it out by size
            potential_blocks = [p for p in potential_blocks if p.length < 0.06]

        if potential_blocks:
            # Take the one nearest the box center
            target_block = min(potential_blocks, key=lambda p: np.linalg.norm(p.center - box.center))
        
        if target_block is None:
            return s.fail('perception')
        
        # Place on the pedestal
        dest = place_on(pedestal, target_block)
        
        # Grasp high to avoid the box walls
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
            # Knob may have merged with the lid part
            knob_part = sc.find('lid')
            if knob_part is None:
                return s.fail('perception')
            
        # Slide back the distance it was opened
        res = slide_lid(r, knob_part, d_open, -actual_open, box_top)
        if isinstance(res, str):
            return s.fail(res)
        s.note(moved=res)

    return None
