from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    1. Open the sliding lid by grasping the knob.
    2. Extract the block from inside.
    3. Place the block on the pedestal.
    4. Close the sliding lid.
    """

    def get_scene_objects(scene):
        # Find the box: the largest block.
        blocks = scene.all(kind='block')
        if not blocks:
            return None, None, None, None
        box = sorted(blocks, key=lambda b: b.length * b.width, reverse=True)[0]
        
        # Find the pedestal: the other block on the table (small square).
        pedestal = None
        for b in blocks:
            if b.id != box.id:
                pedestal = b
                break
        
        # Find the knob: specifically 'knob' kind.
        knob = scene.find('knob')
        # If not found, look for a 'lid' and use it as the pick target.
        lid = scene.find('lid')
        
        return box, pedestal, knob, lid

    # --- Phase 1: Initial Look and Planning ---
    with step(r, 'initial_look') as s:
        sc = see(r)
        box, pedestal, knob, lid = get_scene_objects(sc)
        
        if box is None or pedestal is None:
            return s.fail('perception')
        
        # Determine sliding direction.
        # The knob is the handle; it slides away from the box center along the box axis.
        # Use knob if available, otherwise the lid's knob center.
        if knob:
            knob_xy = knob.center
        elif lid and lid.knob:
            knob_xy = lid.knob['center']
        else:
            return s.fail('perception')
            
        vec = np.array(knob_xy) - np.array(box.center)
        proj = np.dot(vec, box.axis)
        slide_dir = box.axis if proj > 0 else -box.axis
        
        # Original position for closing.
        closed_xy = knob_xy
        # Open position: roughly 8.5 cm out.
        open_xy = np.array(knob_xy) + slide_dir * 0.085
        
        # Z height for the reference point of the knob/lid (middle of underside).
        # The lid's underside is basically at the box's top.
        z_ref = box.top

    # --- Phase 2: Open the lid ---
    with step(r, 'open_lid') as s:
        # To slide without dragging, we pick the knob and move it horizontally.
        # We use place_at with a low hover to plan a suitable grasp.
        open_place = place_at(open_xy, z=z_ref, hover=z_ref + 0.04)
        
        # Pick the knob part (if seen) or the lid part.
        target_part = knob if knob else lid
        if target_part is None:
            return s.fail('perception')
            
        # For small knobs, track_max=None prevents false 'grasp_miss' during lift.
        held, why = pick_for(r, target_part, open_place, track_max=None)
        if held is None:
            return s.fail(why)
        
        # put() is used here to move it to the open position and release.
        # We specify descent_speed to keep it smooth.
        why = put(r, held, open_place, descent_speed=0.01)
        if why:
            return s.fail(why)

    # --- Phase 3: Extract the block ---
    with step(r, 'get_block') as s:
        sc = see(r)
        # The target block is the one that is not the box or pedestal.
        all_blocks = sc.all(kind='block')
        block = None
        for b in all_blocks:
            if b.id != box.id and b.id != pedestal.id:
                block = b
                break
        
        if block is None:
            return s.fail('perception')
        
        # Place the block on the pedestal, aligned with its faces.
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
        # Re-identify the knob/lid for the return trip.
        box_now, _, knob_now, lid_now = get_scene_objects(sc)
        target_part = knob_now if knob_now else lid_now
        
        if target_part is None:
            return s.fail('perception')
            
        # Target is the original closed position.
        close_place = place_at(closed_xy, z=z_ref, hover=z_ref + 0.04)
        
        held, why = pick_for(r, target_part, close_place, track_max=None)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, close_place, descent_speed=0.01)
        if why:
            return s.fail(why)

    return None


