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
        
        # The knob is on the lid; the lid is part of the box assembly.
        # We identify the box as the block the knob is sitting on.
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
    # The lid slides along the box's long axis, moving out the end near the knob.
    with step(r, 'open_lid') as s:
        # The lid slides in the direction of the box's long axis.
        # We determine if it's box.axis or -box.axis based on the knob's position relative to the center.
        u_vec = knob.center - box.center
        direction = box.axis if np.dot(u_vec, box.axis) > 0 else -box.axis
        
        # Slide distance is roughly 8 cm (7.8-8.6 cm). 0.085 is a safe target.
        res, why = move_along(r, along_track(knob, direction, 0.085))
        if res is None:
            return s.fail(why)
        s.note(moved_mm=1000 * res.moved, stopped=res.stopped)

    # Phase 3: Fetch the Block
    # Once open, the block inside becomes visible.
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # Find the block inside the box. It's a block that is not the box and not the pedestal.
        block = sc.find('block', near=box.center, exclude=[box, pedestal])
        if block is None:
            blocks = sc.all('block', exclude=[box, pedestal])
            if not blocks:
                return s.fail('perception')
            # The block is the smallest block remaining.
            blocks.sort(key=lambda b: b.length * b.width)
            block = blocks[0]
        
        # Place the block on top of the pedestal.
        dest = place_on(pedestal, block)
        
        # Use 'mid' grasp for stability on small blocks.
        held, why = pick_for(r, block, dest, at='mid')
        if held is None:
            return s.fail(why)
        
        # Put the block on the pedestal carefully. 
        # 'relax=True' helps prevent pushing the pedestal or tipping the block upon release.
        why = put(r, held, dest, descent_speed=0.01, compliant=True, relax=True)
        if why:
            return s.fail(why)

    # Phase 4: Close the Lid
    # Move the lid back to its original position.
    with step(r, 'close_lid') as s:
        # First attempt: the full path back provided by the library.
        res_close, why_close = move_along(r, res.back)
        
        if res_close is None:
            s.note(reason='full_path_unreachable', detail=why_close)
            # Fallback: Close in smaller stages to avoid IK issues.
            # We must use the part reference from the end of the 'open' move.
            current_knob = res.part
            dist_to_close = res.moved
            closed_so_far = 0.0
            
            while closed_so_far < dist_to_close - 0.005:
                # Move in 2cm increments.
                step_dist = min(0.02, dist_to_close - closed_so_far)
                res_step, why_step = move_along(r, along_track(current_knob, -direction, step_dist))
                if res_step is None:
                    return s.fail(why_step)
                
                current_knob = res_step.part
                closed_so_far += res_step.moved
            
            res_close = res_step
            
        s.note(closed_mm=1000 * res_close.moved)

    return None

