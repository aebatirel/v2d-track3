from lib7x import *
import numpy as np

def slide_knob(r, knob_part, d, dist):
    """
    Slides the lid by grasping the knob and moving it.
    knob_part: can be a 'knob' part or a 'lid' part (which has a .knob record).
    d: unit xy vector of the sliding direction.
    dist: target distance (positive to open, negative to close).
    """
    # Extract knob data regardless of whether it's a 'knob' part or a 'lid' part
    if knob_part.kind == 'lid':
        knob_rec = knob_part.knob
        # For a lid part, the knob center is in the knob record
        spot_xy = knob_rec.center
        spot_z = knob_rec.top
        width = knob_rec.radius * 2
        floor = knob_part.disc.top if hasattr(knob_part, 'disc') else knob_rec.base_top
    else:
        spot_xy = knob_part.center
        spot_z = knob_part.top
        width = knob_part.length
        # The knob sits on the lid, which is roughly box-top height
        floor = spot_z - width 

    spot = np.r_[spot_xy, spot_z]
    z_grasp = spot_z - 0.005 # Grasp slightly below the top
    
    # The jaws should close across the sliding direction d
    az_grasp = np.arctan2(d[1], d[0]) + np.pi / 2

    def find_grasp(attempt):
        # Try two opposite azimuths for the grasp.
        az = [az_grasp, az_grasp + np.pi]
        return plan_grasp(r, spot_xy, width, spot_z + 0.005, z=z_grasp, floor=floor, ref=spot, az=az)

    with step(r, 'pick_knob') as s:
        # lift=0.0 because we are sliding; track_max=None as it's a constrained motion
        held, why = pick(r, find_grasp, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)

    p0, R = r.tcp(), held.R()
    direction_vec = np.r_[d, 0.0]
    
    # Slide in small increments to detect the end-stop via TCP lag
    # A slightly higher lag threshold (12mm) avoids premature stops due to friction
    moved = 0.0
    step_size = 0.004
    total_steps = int(abs(dist) / step_size)
    
    for i in range(1, total_steps + 1):
        x = i * step_size * np.sign(dist)
        # Slower speed to reduce the force applied to the box
        ok, off = r.move_line(p0 + direction_vec * x, R, 0.15)
        if not ok:
            break
        
        # Check for resistance
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.012:
            moved = float((r.tcp_measured() - p0) @ direction_vec)
            break
        moved = x

    r.relax(R)
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved

def run(r, sk, **options):
    # Phase 1: Open the Lid
    with step(r, 'initial_look') as s:
        sc = see(r)
        box = sc.find('block') # Largest block is the box
        pedestal = sc.find('block', exclude=[box])
        knob = sc.find('knob')
        
        if box is None or pedestal is None or knob is None:
            return s.fail('perception')
        
        # Sliding direction: long axis of the box, pointing towards the knob
        axis = box.axis
        d_open = axis * np.sign((knob.center - box.center) @ axis)

    with step(r, 'open_lid') as s:
        # Slide lid out until it hits the stop (max ~8.6cm)
        moved_open = slide_knob(r, knob, d_open, 0.10)
        if isinstance(moved_open, str):
            return s.fail(moved_open)
        s.note(moved=moved_open)

    # Phase 2: Fetch the Block
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # The block is a small block now visible inside the box
        target_block = None
        for p in sc.parts:
            if p == box or p == pedestal or p.kind == 'lid':
                continue
            # Target block is small (~2cm) and near the box center
            if p.length < 0.04 and np.linalg.norm(p.center - box.center) < 0.12:
                target_block = p
                break
        
        if target_block is None:
            # If not seen, maybe the lid didn't open enough? 
            # But we've already tried opening.
            return s.fail('perception')
        
        # Place the block upright on the pedestal
        dest = place_on(pedestal, target_block)
        
        # Use at='top' to ensure we don't hit the box walls during extraction
        held, why = pick_for(r, target_block, dest, at='top')
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    # Phase 3: Close the Lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the knob or the lid to get the handle
        knob_part = sc.find('knob')
        if knob_part is None:
            knob_part = sc.find('lid')
            
        if knob_part is None:
            return s.fail('perception')
            
        # Slide back to the closed position
        res = slide_knob(r, knob_part, d_open, -0.12) # Negative distance to close
        if isinstance(res, str):
            return s.fail(res)
        s.note(moved=res)

    return None
