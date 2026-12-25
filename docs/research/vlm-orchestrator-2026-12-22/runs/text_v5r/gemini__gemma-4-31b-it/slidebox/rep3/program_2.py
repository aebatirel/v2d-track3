from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Fetch the block from the sliding-lid box.
    1. Open the sliding lid by its knob.
    2. Take the block from inside the box.
    3. Place the block on the pedestal.
    4. Close the sliding lid.
    """
    
    # Constants from task description
    LID_OPEN_DIST = 0.09  # Approx 8-9 cm
    BOX_TICKNESS = 0.004
    
    with step(r, 'initial_look') as s:
        sc = see(r)
        # The lid is identified as 'lid' per API if it has a knob and a plate.
        lid = sc.find('lid')
        # The pedestal is a square block. The box is underneath the lid.
        # In provided traces, the box was not seen as a separate 'block', only the pedestal.
        pedestal = sc.find('block')
        
        if lid is None or pedestal is None:
            # Fallback: find any lid and any block
            lid = sc.find('lid')
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            # The pedestal is the smaller block (3-4cm), the box (if seen) is larger (11cm)
            pedestal = min(blocks, key=lambda b: b.length)
            
        if lid is None or pedestal is None:
            return s.fail('perception')
        
        # Store initial lid center to ensure it's closed properly later
        lid_start_center = lid.center

    # Determine the slide direction from the lid center to the knob center.
    # The lid slides out over the end the knob is near.
    knob = lid.knob
    knob_center = knob['center']
    slide_dir = knob_center - lid.center
    slide_dir /= np.linalg.norm(slide_dir)

    with step(r, 'open_lid') as s:
        # To open the lid, we grasp the knob and pull it along the slide direction.
        # We use a place_at to guide pick_for to the knob.
        grasp_place = place_at(knob_center, z=knob['top'])
        held_lid, why = pick_for(r, lid, grasp_place)
        if held_lid is None:
            return s.fail(why)
            
        # Lift slightly to reduce rail friction, then pull out.
        r.lift(0.01)
        
        # Use move_object to shift the lid's reference point.
        # Reference point for lid is the middle of the plate's underside.
        current_ref = held_lid.where(r)
        target_ref_open = current_ref + slide_dir * LID_OPEN_DIST
        
        # Move the lid while keeping it horizontal to avoid dragging the box.
        move_object(r, held_lid, place_at(target_ref_open, z=current_ref[2]), T=2.0)
        
        let_go(r, held_lid)

    with step(r, 'get_block') as s:
        sc = see(r)
        # The target block is now visible inside the box.
        # It is the 'block' that is not the pedestal.
        target_block = None
        for b in sc.all('block'):
            if b.id != pedestal.id:
                target_block = b
                break
        
        if target_block is None:
            # If not seen, look again or fail.
            return s.fail('perception')
            
        # Place the block on the pedestal.
        dest = place_on(pedestal, target_block)
        held_block, why = pick_for(r, target_block, dest)
        if held_block is None:
            return s.fail(why)
            
        why_put = put(r, held_block, dest)
        if why_put:
            return s.fail(why_put)

    with step(r, 'close_lid') as s:
        sc = see(r)
        lid_open = sc.find('lid')
        if lid_open is None:
            return s.fail('perception')

        # Grasp the knob again to close the lid.
        knob_open = lid_open.knob
        grasp_place_close = place_at(knob_open['center'], z=knob_open['top'])
        held_lid_close, why = pick_for(r, lid_open, grasp_place_close)
        if held_lid_close is None:
            return s.fail(why)
            
        r.lift(0.01)
        
        # Move the lid back to its original center to ensure it's closed.
        current_ref_close = held_lid_close.where(r)
        # We target the initial center saved at the start.
        move_object(r, held_lid_close, place_at(lid_start_center, z=current_ref_close[2]), T=2.0)
        
        let_go(r, held_lid_close)

    return None
