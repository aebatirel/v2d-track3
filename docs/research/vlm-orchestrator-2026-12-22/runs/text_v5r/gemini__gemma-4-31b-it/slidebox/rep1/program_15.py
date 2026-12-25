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
        
        # Pedestal is a small block. Box may also be seen as a block or rack.
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception')
        
        # Pedestal is ~3.5cm, Box is ~11cm. The smallest block is the pedestal.
        pedestal = min(all_blocks, key=lambda b: b.length)
        s.note(lid_id=lid.id, pedestal_id=pedestal.id)

    # --- Step 2: Open Lid ---
    # We try sliding the lid along its axis. The knob is on the end that slides out.
    # To avoid unreachable poses, we determine which direction (axis or -axis)
    # is more reachable or simply try both.
    slide_dir_candidate = np.array(lid.axis)
    z_ref = lid.knob.base_top - 0.004
    
    def try_slide(target_dist):
        # The lid's center in the record is the knob's center.
        knob_center = np.array(lid.center)
        target_xy = knob_center + slide_dir_candidate * target_dist
        dest = place_at(target_xy, z=z_ref, hover=z_ref + 0.02)
        held, why = pick_for(r, lid, dest)
        if held is None:
            return None, why
        why_put = put(r, held, dest)
        if why_put:
            return None, why_put
        return True, None

    with step(r, 'open_lid') as s:
        # Try sliding out (positive dist).
        success, why = try_slide(0.082)
        if not success:
            # Try the opposite direction for the slide.
            # We flip the candidate axis and try again.
            # Re-seeing the lid to get current state.
            sc_retry = see(r)
            lid_retry = sc_retry.get(lid)
            if lid_retry:
                # We need to update our candidate axis and state.
                # Since we didn't move the lid yet, we just flip.
                # However, we can't easily redefine 'slide_dir_candidate' inside the function
                # without updating the closure or passing it. Let's just use a local flip.
                # We use a different function call for the flip.
                
                # Redefining the try_slide for the flip:
                def try_slide_flipped(target_dist):
                    knob_center = np.array(lid_retry.center)
                    target_xy = knob_center - slide_dir_candidate * target_dist
                    dest = place_at(target_xy, z=z_ref, hover=z_ref + 0.02)
                    held, why = pick_for(r, lid_retry, dest)
                    if held is None:
                        return None, why
                    why_put = put(r, held, dest)
                    if why_put:
                        return None, why_put
                    return True, None
                
                success, why = try_slide_flipped(0.082)
                if success:
                    # The correct slide direction was -slide_dir_candidate.
                    actual_slide_dir = -slide_dir_candidate
                else:
                    return s.fail(why)
            else:
                return s.fail('perception')
        else:
            actual_slide_dir = slide_dir_candidate

    # --- Step 3: Fetch Block ---
    with step(r, 'fetch_block') as s:
        # Ensure arm is folded and take a clean look.
        r.home()
        sc = see(r)
        
        # The target block is the one that is NOT the pedestal.
        # We find all blocks and pick the one closest to the lid (which is the box).
        all_blocks = sc.all('block')
        if not all_blocks:
            return s.fail('perception')
            
        # The pedestal might be seen as a block. The inner block also as a block.
        # Distinguish by position: inner block is near the lid.
        lid_now = sc.get(lid)
        if lid_now is None:
            return s.fail('perception')
        
        # Target block is the one closest to the lid's center (the box location).
        target_block = min(all_blocks, key=lambda b: np.linalg.norm(np.array(b.center) - np.array(lid_now.center)))
        
        # Safety: If we only found the pedestal, then perception failed.
        if target_block.id == pedestal.id and len(all_blocks) < 2:
            return s.fail('perception')
            
        # Place the block upright on the pedestal, aligned with pedestal's faces.
        # Recalculate pedestal in current scene.
        ped_now = sc.get(pedestal)
        if ped_now is None:
            # Fallback: find the block furthest from the lid.
            ped_now = max(all_blocks, key=lambda b: np.linalg.norm(np.array(b.center) - np.array(lid_now.center)))

        dest_ped = place_on(ped_now, target_block, orient=('faces', ped_now.box.yaw))
        
        # Grasp the block at mid-height to clear the box walls.
        held, why = pick_for(r, target_block, dest_ped, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_ped)
        if why:
            return s.fail(why)

    # --- Step 4: Close Lid ---
    with step(r, 'close_lid') as s:
        r.home()
        sc = see(r)
        lid_now = sc.get(lid)
        if lid_now is None:
            return s.fail('perception')
        
        # To close, move the knob in the opposite slide direction.
        knob_current = np.array(lid_now.center)
        # Move it slightly more than the open distance to ensure it hits the stop.
        target_closed_xy = knob_current - actual_slide_dir * 0.085
        
        dest_closed = place_at(target_closed_xy, z=z_ref, hover=z_ref + 0.02)
        
        held, why = pick_for(r, lid_now, dest_closed)
        if held is None:
            # Attempting to close the lid is necessary, but if we can't grasp, we report.
            s.note(close_grasp_failed=why)
            return None 
            
        why = put(r, held, dest_closed)
        if why:
            s.note(close_put_failed=why)

    return None

