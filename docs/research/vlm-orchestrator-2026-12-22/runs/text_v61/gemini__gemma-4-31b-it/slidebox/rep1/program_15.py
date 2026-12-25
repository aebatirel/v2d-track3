from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid of a box open by its knob.
    2. Take out the block that stands inside.
    3. Stand it on the pedestal beside the box.
    4. Slide the lid closed again, without dragging the box.
    """

    # Step 1: Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The knob is on the lid. Initially, the lid and box are often seen as one block.
        # According to the API and traces, knob.on is the part it sits on.
        lid_box = knob.on
        if lid_box is None:
            # Fallback: find the largest block near the knob.
            lid_box = sc.find('block', near=knob.center, within=0.05)
            if lid_box is None:
                return s.fail('perception')

        # The pedestal is the other block on the table.
        pedestal = sc.find('block', exclude=[lid_box])
        if pedestal is None:
            return s.fail('perception')
        
        # Store the starting position of the knob to close the lid later.
        initial_knob_center = np.array(knob.center)
        
        # The lid slides out along the long axis of the box.
        # The direction of the slide is from the box center towards the knob.
        # We use the center of lid_box (the box+lid assembly) as a reference.
        vec = np.array(knob.center) - np.array(lid_box.center)
        norm = np.linalg.norm(vec)
        if norm < 1e-3:
            return s.fail('perception')
        slide_dir = vec / norm

    # Step 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # The lid slides out approx 8 cm.
        # The target position is the initial position plus the sliding distance.
        target_open_xy = initial_knob_center + slide_dir * 0.082
        
        # The knob's reference point (underside) is at the top of the box.
        z_knob_ref = lid_box.top
        
        # We use a place_at for the knob's target position.
        # We set a hover height to ensure the arm doesn't hit the box walls.
        dest_open = place_at(target_open_xy, z=z_knob_ref, hover=z_knob_ref + 0.04)
        
        # Grasp the knob at mid-height.
        held, why = pick_for(r, knob, dest_open, at='mid')
        if held is None:
            return s.fail(why)
            
        # Move the knob to open the lid.
        why = put(r, held, dest_open)
        if why:
            return s.fail(why)

    # Step 3: Fetch the block from inside the box
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # Now that the lid is open, the block inside should be visible.
        # It is the smallest block that isn't the pedestal or the box/lid.
        all_blocks = sc.all(kind='block')
        
        candidates = []
        for b in all_blocks:
            # Exclude the pedestal and the box (or lid).
            # We use IDs to ensure we are referring to the same objects.
            if b.id != pedestal.id and b.id != lid_box.id:
                # Also exclude anything that is clearly too large to be the target block.
                if b.length < 0.05: 
                    candidates.append(b)
        
        if not candidates:
            # Sometimes the box/lid might be fragmented or re-identified.
            # Let's find the smallest block that isn't the pedestal.
            candidates = [b for b in all_blocks if b.id != pedestal.id]
            if not candidates:
                return s.fail('perception')
        
        # The target block is the smallest one.
        block = min(candidates, key=lambda p: p.length)
        
        # Refresh the pedestal from the current look.
        ped_now = sc.get(pedestal)
        if ped_now is None:
            return s.fail('perception')
            
        # Goal: Place the block on top of the pedestal.
        # Align the block with the pedestal's faces if possible.
        yaw = ped_now.box.yaw if (ped_now.box) else None
        orient = ('faces', yaw) if yaw is not None else None
        dest_block = place_on(ped_now, block, orient=orient)
        
        # Crucial: use 'top' grasp. The block is inside the box, and the gripper
        # must reach down without hitting the box's side walls.
        held, why = pick_for(r, block, dest_block, at='top')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_block)
        if why:
            return s.fail(why)

    # Step 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the knob again.
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The lid is closed when the knob returns to its initial center.
        # We reuse the reference height from before.
        z_knob_ref = lid_box.top
        dest_closed = place_at(initial_knob_center, z=z_knob_ref, hover=z_knob_ref + 0.04)
        
        held, why = pick_for(r, knob, dest_closed, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_closed)
        if why:
            return s.fail(why)

    return None
