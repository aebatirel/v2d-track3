from lib7x import *
import numpy as np

def grasp_knob(r, knob, slide_dir):
    """
    Helper to plan a grasp for the lid knob and return the plan.
    """
    az_val = np.arctan2(slide_dir[1], slide_dir[0]) + np.pi/2
    spot = np.r_[knob.center, (knob.top + knob.base) / 2]
    width = 2 * knob.radius
    top = knob.top + 0.005
    floor = knob.base
    
    def find_plan(attempt):
        # The jaws should close across the slide direction.
        return plan_grasp(r, spot[:2], width, top, z=spot[2], floor=floor, ref=spot, 
                          az=[az_val, az_val + np.pi], first_ok=False, flip=attempt == 1)
    
    return find_plan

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
        
        # Box is the largest block, Pedestal is the second largest.
        blocks.sort(key=lambda b: b.length * b.width, reverse=True)
        box = blocks[0]
        pedestal = blocks[1]
        
        # Lid slides along the box's long axis.
        # The knob is near the end that opens; slide_dir is the direction from box center to that end.
        slide_dir = np.sign(np.dot(knob.center - box.center, box.axis)) * box.axis
        slide_dir_3d = np.r_[slide_dir, 0.0]

    # Phase 2: Open the lid
    with step(r, 'open_lid') as s:
        # Plan a grasp for the knob.
        find_knob_plan = grasp_knob(r, knob, slide_dir)
        held, why = pick(r, find_knob_plan, retries=1, lift=0.0, back_up=0.05, track_max=None)
        if held is None:
            return s.fail(why)
        
        p0 = r.tcp()  # Save the closed position of the knob
        R = held.R()
        
        # Move the lid out (approx 10cm to hit the stop).
        r.move_line(p0 + slide_dir_3d * 0.10, R, T=2.0)
        
        r.open(held.plan.gap_open)
        r.home()

    # Phase 3: Fetch the block from inside
    with step(r, 'pick_block') as s:
        sc = see(r)
        all_blocks = sc.all(kind='block')
        if not all_blocks:
            return s.fail('perception')
        
        # The target block is the smallest.
        all_blocks.sort(key=lambda b: b.length * b.width)
        target_block = all_blocks[0]
        
        # Find the pedestal again (it's the one that isn't the box or target block).
        #- Box is the largest block in the current look.
        current_blocks_sorted = sc.all(kind='block')
        current_blocks_sorted.sort(key=lambda b: b.length * b.width, reverse=True)
        box_now = current_blocks_sorted[0]
        
        pedestal_now = None
        for b in all_blocks:
            if b != target_block and b != box_now:
                pedestal_now = b
                break
        
        if target_block is None or pedestal_now is None:
            return s.fail('perception')
        
        # Place the block on top of the pedestal.
        dest = place_on(pedestal_now, target_block)
        
        # Use 'top' grasp to avoid collisions with the box walls.
        held_block, why = pick_for(r, target_block, dest, at='top')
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
        
        # Use the same grasp strategy.
        find_knob_plan_now = grasp_knob(r, knob_now, slide_dir)
        held_knob, why = pick(r, find_knob_plan_now, retries=1, lift=0.0, back_up=0.05, track_max=None)
        if held_knob is None:
            return s.fail(why)
        
        R_knob = held_knob.R()
        # Move the TCP back to the original closed position p0.
        # Since p0 was the TCP position when the lid was closed, this closes the lid.
        r.move_line(p0, R_knob, T=2.0)
        
        r.open(held_knob.plan.gap_open)
        r.home()

    return None
