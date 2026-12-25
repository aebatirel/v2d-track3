from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Take out the block that stands inside.
    3. Stand it on the pedestal beside the box.
    4. Slide the lid closed again.
    """
    
    # Phase 1: Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        # The pedestal is the only block visible at the start.
        pedestal = sc.find('block')
        
        if lid is None or pedestal is None:
            return s.fail('perception')
        
        s.note(lid_id=lid.id, pedestal_id=pedestal.id)

    # Phase 2: Slide the Lid Open
    with step(r, 'open_lid') as s:
        # For a 'lid' part, pick_for is designed to grasp the knob.
        # We use a dummy place to plan the grasp.
        dest_dummy = place_at(lid.center)
        held_lid, why = pick_for(r, lid, dest_dummy)
        if held_lid is None:
            return s.fail(why)
        
        # The lid slides out in the direction from its center to its knob center.
        # lid.knob is a record containing 'center'.
        knob_center = lid.knob['center']
        lid_center = lid.center
        slide_dir = np.array(knob_center) - np.array(lid_center)
        slide_dir = slide_dir / np.linalg.norm(slide_dir)
        
        # Move the TCP linearly along the slide direction.
        # Get current pose (position and orientation) to maintain the grasp.
        current_pose = r.fk(r.q)
        p0 = current_pose.p
        R0 = current_pose.R
        
        # Move approx 10cm to ensure it's fully open.
        p1 = p0 + slide_dir * 0.1
        r.move_line(p1, R0, T=2.0)
        
        let_go(r, held_lid)
        s.note(lid_opened=True)

    # Phase 3: Extract Block and Place on Pedestal
    with step(r, 'fetch_block') as s:
        # Look again to find the block now that the lid is open.
        sc = see(r)
        all_blocks = sc.all('block')
        
        # Identify the block inside the box.
        # Filter out the pedestal by ID.
        candidates = [b for b in all_blocks if b.id != pedestal.id]
        if not candidates:
            return s.fail('perception')
        
        # The target block is the smaller one.
        target_block = min(candidates, key=lambda b: b.length)
        
        # Plan destination: on top of the pedestal.
        # place_on handles centering and height.
        dest_ped = place_on(pedestal, target_block)
        
        held_block, why = pick_for(r, target_block, dest_ped)
        if held_block is None:
            return s.fail(why)
            
        why = put(r, held_block, dest_ped)
        if why:
            return s.fail(why)
        
        s.note(block_placed=True)

    # Phase 4: Slide the Lid Closed
    with step(r, 'close_lid') as s:
        # Look again to find the lid's new position.
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
            
        # Grab the knob again.
        dest_dummy = place_at(lid.center)
        held_lid, why = pick_for(r, lid, dest_dummy)
        if held_lid is None:
            return s.fail(why)
            
        # Slide back in the opposite direction.
        knob_center = lid.knob['center']
        lid_center = lid.center
        slide_dir = np.array(knob_center) - np.array(lid_center)
        slide_dir = slide_dir / np.linalg.norm(slide_dir)
        
        current_pose = r.fk(r.q)
        p0 = current_pose.p
        R0 = current_pose.R
        
        # Move back by 10cm to hit the end stop.
        p1 = p0 - slide_dir * 0.1
        r.move_line(p1, R0, T=2.0)
        
        let_go(r, held_lid)
        s.note(lid_closed=True)

    return None

