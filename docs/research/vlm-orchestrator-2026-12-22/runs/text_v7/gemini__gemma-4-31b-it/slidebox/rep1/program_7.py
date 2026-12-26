from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Take out the block and place it on the pedestal.
    3. Slide the lid closed again, without dragging the box.
    """

    # Phase 1: Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The knob is on the lid; identify the box (the block the knob is on).
        box = sc.get(knob.on)
        if box is None or box.kind != 'block':
            # Fallback: the box is the largest block in the scene.
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            blocks.sort(key=lambda b: b.length * b.width, reverse=True)
            box = blocks[0]
            
        # The pedestal is the other block in the scene.
        pedestal = sc.find('block', exclude=[box])
        if pedestal is None:
            return s.fail('perception')
        
        s.note(box_id=box.id, pedestal_id=pedestal.id, knob_id=knob.id)

    # Phase 2: Open the Lid
    with step(r, 'open_lid') as s:
        # The lid slides along the box's long axis, moving out the end near the knob.
        u_vec = knob.center - box.center
        # Direction to open: the direction from center to knob along the box axis.
        direction = box.axis if np.dot(u_vec, box.axis) > 0 else -box.axis
        
        # Slide distance: 8cm is the target, 0.085 covers the range.
        # Use 'auto' (grip) to pull it open.
        res, why = move_along(r, along_track(knob, direction, 0.085))
        if res is None:
            return s.fail(why)
        s.note(moved_mm=1000 * res.moved, stopped=res.stopped)

    # Phase 3: Fetch the Block
    with step(r, 'fetch_block') as s:
        # Look again to find the block now that the lid is open.
        sc = see(r)
        # Block is the one inside the box (not box, not pedestal).
        block = sc.find('block', near=box.center, exclude=[box, pedestal])
        if block is None:
            blocks = sc.all('block', exclude=[box, pedestal])
            if not blocks:
                return s.fail('perception')
            # Fallback: smallest remaining block.
            blocks.sort(key=lambda b: b.length * b.width)
            block = blocks[0]
        
        # Goal: stand it on the pedestal.
        dest = place_on(pedestal, block)
        
        # Use 'mid' for a stable grasp on the block.
        held, why = pick_for(r, block, dest, at='mid')
        if held is None:
            return s.fail(why)
        
        # Put carefully to avoid shifting the pedestal or dropping.
        # compliant=True helps it seat correctly; relax=True prevents pushing upon release.
        why = put(r, held, dest, descent_speed=0.01, compliant=True, relax=True)
        if why:
            return s.fail(why)

    # Phase 4: Close the Lid
    with step(r, 'close_lid') as s:
        # We need a fresh look to get the knob's current position.
        sc = see(r)
        current_knob = sc.find('knob')
        if current_knob is None:
            return s.fail('perception')
        
        # The 'unreachable' failures during closing often occur because the 'grip' (pull)
        # kinematics are different from the 'press' (push) kinematics.
        # Using hold='press' allows the robot to push the knob closed with the fingertips.
        # We move in the opposite direction of the opening.
        res_close, why_close = move_along(
            r, 
            along_track(current_knob, -direction, 0.085), 
            hold='press'
        )
        
        if res_close is None:
            s.note(reason='press_failed', detail=why_close)
            # Fallback: try smaller increments if the full path fails.
            closed_so_far = 0.0
            total_to_close = 0.085
            while closed_so_far < total_to_close - 0.005:
                step_dist = min(0.02, total_to_close - closed_so_far)
                res_step, why_step = move_along(
                    r, 
                    along_track(current_knob, -direction, step_dist), 
                    hold='press'
                )
                if res_step is None:
                    return s.fail(why_step)
                current_knob = res_step.part
                closed_so_far += res_step.moved
            res_close = res_step
            
        s.note(closed_mm=1000 * res_close.moved if res_close else 0)

    return None


