from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Identify the lid and the pedestal.
    2. Slide the lid open by moving the knob outward.
    3. Retrieve the block from inside the box and place it on the pedestal.
    4. Slide the lid closed by moving the knob inward.
    """

    # --- Step 1: Initial Perception ---
    with step(r, 'initial_perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The pedestal is a small block. If the box is also seen as a block,
        # the pedestal will be the smaller one.
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception')
        
        # Pedestal is ~3.5cm, Box is ~11cm.
        pedestal = min(all_blocks, key=lambda b: b.length)
        
        s.note(lid_id=lid.id, pedestal_id=pedestal.id)

    # --- Slide Geometry ---
    # The lid's center (in the record) is the knob's center.
    knob_center = np.array(lid.center)
    
    # The slide direction is along the lid's long axis.
    # It is roughly radial from the robot base.
    axis = np.array(lid.axis)
    radial_vec = radial(knob_center)
    slide_dir = axis if np.dot(axis, radial_vec) > 0 else -axis
    
    # The plate is ~4mm thick. The reference point is the plate's underside.
    # lid.knob.base_top is the top of the plate.
    z_ref = lid.knob.base_top - 0.004

    # --- Step 2: Open Lid ---
    with step(r, 'open_lid') as s:
        # Target the knob to move outward by ~8.2 cm.
        target_open_xy = knob_center + slide_dir * 0.082
        
        # We use place_at with a height that maintains the lid's position.
        # The reference point (plate underside) stays at z_ref.
        dest_open = place_at(target_open_xy, z=z_ref, hover=z_ref + 0.02)
        
        # pick_for on a 'lid' targets the knob.
        held, why = pick_for(r, lid, dest_open)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest_open)
        if why:
            return s.fail(why)

    # --- Step 3: Fetch Block ---
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # The block is now visible. It's the block that isn't the pedestal.
        target_block = None
        all_blocks = sc.all('block')
        for b in all_blocks:
            if b.id != pedestal.id:
                target_block = b
                break
        
        if target_block is None:
            return s.fail('perception')
        
        # Place the block upright on the pedestal, aligned with the pedestal's faces.
        dest_ped = place_on(pedestal, target_block, orient=('faces', pedestal.box.yaw))
        
        # Grasp the block at mid-height to ensure we clear the box walls.
        held, why = pick_for(r, target_block, dest_ped, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_ped)
        if why:
            return s.fail(why)

    # --- Step 4: Close Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        lid_now = sc.get(lid)
        if lid_now is None:
            return s.fail('perception')
        
        # Find the current knob center to calculate the return path.
        knob_current = np.array(lid_now.center)
        
        # To close, we move the knob back in the opposite slide direction.
        # We move a bit more than the open distance to ensure it hits the end stop.
        target_closed_xy = knob_current - slide_dir * 0.085
        
        dest_closed = place_at(target_closed_xy, z=z_ref, hover=z_ref + 0.02)
        
        held, why = pick_for(r, lid_now, dest_closed)
        if held is None:
            # Closing the lid is necessary for success, but we try our best.
            s.note(close_grasp_failed=why)
            return None
            
        why = put(r, held, dest_closed)
        if why:
            s.note(close_put_failed=why)

    return None

