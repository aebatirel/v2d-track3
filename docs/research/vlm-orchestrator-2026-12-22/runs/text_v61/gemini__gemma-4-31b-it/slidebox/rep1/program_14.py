from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid of a box open by its knob.
    2. Take out the block that stands inside.
    3. Stand it on the pedestal beside the box.
    4. Slide the lid closed again.
    """

    # Step 1: Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The knob is on the lid.
        lid = knob.on
        if lid is None:
            # Fallback: find the part the knob is nearest to
            lid = sc.find('block', near=knob.center, within=0.05)
            if lid is None:
                lid = sc.find('disc', near=knob.center, within=0.05)
            if lid is None:
                return s.fail('perception')

        # Find the box and pedestal.
        # Filter out the knob and lid to find other objects on the table.
        others = [p for p in sc.all() if p.id not in (knob.id, lid.id)]
        if len(others) < 2:
            return s.fail('perception')
        
        # According to the task, the box is larger than the pedestal.
        # The box might be seen as a 'block' or a 'rack' (due to rails).
        sorted_others = sorted(others, key=lambda p: p.length, reverse=True)
        box = sorted_others[0]
        pedestal = sorted_others[1]
        
        # Record initial position of the knob to close the lid later.
        initial_knob_center = np.array(knob.center)
        
        # Determine the sliding direction.
        # The lid slides out from the box center towards the knob.
        vec = np.array(knob.center) - np.array(box.center)
        norm = np.linalg.norm(vec)
        if norm < 1e-3:
            return s.fail('perception')
        slide_dir = vec / norm

    # Step 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # The lid slides out approx 8 cm.
        target_open_xy = initial_knob_center + slide_dir * 0.082
        
        # Z for the knob's reference point: approx the top of the box.
        z_knob = box.top
        # Use a moderate hover height to balance clearance and reachability.
        dest_open = place_at(target_open_xy, z=z_knob, hover=z_knob + 0.03)
        
        # Grip the knob at mid-height.
        held, why = pick_for(r, knob, dest_open, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_open)
        if why:
            return s.fail(why)

    # Step 3: Fetch the block from inside
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # The target block is now visible. It's the smallest block that isn't the pedestal or box.
        candidates = [p for p in sc.all(kind='block') if p.id not in (box.id, lid.id, pedestal.id)]
        if not candidates:
            # If the box was seen as a rack, it wouldn't be in the block list.
            # Find any block that isn't the pedestal.
            all_blocks = sc.all(kind='block')
            candidates = [p for p in all_blocks if p.id != pedestal.id]
            
        if not candidates:
            return s.fail('perception')
        
        # The target block is the smallest.
        block = min(candidates, key=lambda p: p.length)
        
        # Goal: Place the block on top of the pedestal.
        # Re-get the pedestal from the current scene to ensure updated measurements.
        ped_now = sc.get(pedestal)
        if ped_now is None:
            return s.fail('perception')
            
        # Align the block with the pedestal's faces if possible.
        yaw = ped_now.box.yaw if (ped_now.box) else None
        orient = ('faces', yaw) if yaw is not None else None
        dest_block = place_on(ped_now, block, orient=orient)
        
        # Use 'top' grasp to ensure the gripper clears the box walls.
        held, why = pick_for(r, block, dest_block, at='top')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_block)
        if why:
            return s.fail(why)

    # Step 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        z_knob = box.top
        dest_closed = place_at(initial_knob_center, z=z_knob, hover=z_knob + 0.03)
        
        held, why = pick_for(r, knob, dest_closed, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_closed)
        if why:
            return s.fail(why)

    return None
