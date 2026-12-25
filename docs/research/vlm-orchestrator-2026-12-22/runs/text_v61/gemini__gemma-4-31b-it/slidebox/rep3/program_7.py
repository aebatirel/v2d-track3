from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    1. Identify the box, pedestal, and the knob on the sliding lid.
    2. Slide the lid open by grasping the knob and moving it horizontally.
    3. Extract the block from the box and place it on the pedestal.
    4. Slide the lid closed by grasping the knob again.
    """

    def get_scene_objects(sc):
        # The box and pedestal are blocks.
        blocks = sc.all(kind='block')
        if not blocks:
            return None, None, None
        
        # Sort by area to distinguish the box (largest) and pedestal (middle).
        sorted_blocks = sorted(blocks, key=lambda b: b.length * b.width, reverse=True)
        box = sorted_blocks[0]
        pedestal = sorted_blocks[1] if len(sorted_blocks) >= 2 else None
        knob = sc.find('knob')
        return box, pedestal, knob

    # --- Phase 1: Initial Perception ---
    with step(r, 'initial_look') as s:
        sc = see(r)
        box, pedestal, knob = get_scene_objects(sc)
        if box is None or pedestal is None or knob is None:
            return s.fail('perception')
        
        # Determine sliding direction: the knob is at the end that slides out.
        # The lid slides along the box's long axis.
        vec = np.array(knob.center) - np.array(box.center)
        proj = np.dot(vec, box.axis)
        slide_dir = box.axis if proj > 0 else -box.axis
        
        # Save original closed position for later.
        closed_xy = np.array(knob.center)
        # Target open position.
        open_xy = closed_xy + slide_dir * 0.085
        # Z reference point for the knob is the lid's underside (box top).
        z_ref = box.top

    # --- Phase 2: Open the lid ---
    with step(r, 'open_lid') as s:
        # Use a Place at the target to plan a grasp that works for the whole motion.
        open_place = place_at(open_xy, z=z_ref)
        
        # We use lift=0 to avoid lifting the lid off the rails, which could move the box.
        # track_max=None prevents false 'grasp_miss' for small knobs.
        held, why = pick_for(r, knob, open_place, lift=0, track_max=None)
        if held is None:
            return s.fail(why)
        
        # Manually move to target_xy to avoid the lift/descend sequence of put().
        tcp_end = held.tcp_for(open_xy, 0)
        r.move_line(tcp_end, held.plan.R, T=2.0)
        
        # Release and clear the area.
        r.open(0.05)
        r.lift(0.05, held.plan.R, T=1.0)
        r.home()

    # --- Phase 3: Extract the block ---
    with step(r, 'get_block') as s:
        sc = see(r)
        # Identify the small block inside the box (now visible).
        all_blocks = sc.all(kind='block')
        block = None
        for b in all_blocks:
            if b.id != box.id and b.id != pedestal.id:
                block = b
                break
        
        if block is None:
            return s.fail('perception')
        
        # Place block on pedestal, aligning faces.
        dest = place_on(pedestal, block, orient=('faces', pedestal.box.yaw))
        
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # --- Phase 4: Close the lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Re-identify the knob and box in the current look.
        box_now, _, knob_now = get_scene_objects(sc)
        if knob_now is None:
            return s.fail('perception')
            
        # Plan the return trip to the closed position.
        close_place = place_at(closed_xy, z=box_now.top)
        
        held, why = pick_for(r, knob_now, close_place, lift=0, track_max=None)
        if held is None:
            return s.fail(why)
        
        # Move back to the closed position.
        tcp_end = held.tcp_for(closed_xy, 0)
        r.move_line(tcp_end, held.plan.R, T=2.0)
        
        # Release and fold away.
        r.open(0.05)
        r.lift(0.05, held.plan.R, T=1.0)
        r.home()

    return None

