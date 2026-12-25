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

    def find_knob_and_box(scene):
        # The knob can be seen as 'knob' or as part of a 'lid'.
        knob = scene.find('knob')
        lid = scene.find('lid')
        
        # The box is the largest block.
        blocks = scene.all(kind='block')
        if not blocks:
            return None, None, None
        box = sorted(blocks, key=lambda b: b.length * b.width, reverse=True)[0]
        
        if knob:
            return knob, box, knob.center
        if lid:
            # For a 'lid' part, the knob's position is in lid.knob['center']
            # We treat the lid as the handle for grasping, but pick_for needs a Part.
            # However, the API suggests pick_for works on the 'lid' if we want the knob.
            # Let's try to find a part that acts as the knob.
            return lid, box, lid.knob['center']
        return None, box, None

    # --- Phase 1: Initial Look ---
    with step(r, 'initial_look') as s:
        sc = see(r)
        knob, box, knob_xy = find_knob_and_box(sc)
        pedestal = sc.find('block', exclude=[box] if box else [])
        
        if knob is None or box is None or pedestal is None:
            return s.fail('perception')
        
        # Identify sliding direction: along the box's long axis.
        # The lid slides out in the direction of the knob from the center.
        vec = np.array(knob_xy) - np.array(box.center)
        # Project vec onto box.axis to get the precise sliding direction.
        proj = np.dot(vec, box.axis)
        slide_dir = box.axis if proj > 0 else -box.axis
        
        # The reference point for the knob/lid is the middle of its underside.
        # We'll use the box's top as the base height.
        knob_z = box.top

    # --- Phase 2: Open the lid ---
    with step(r, 'open_lid') as s:
        # Lid slides out 7.8-8.6 cm.
        open_dist = 0.08
        open_xy = np.array(knob_xy) + slide_dir * open_dist
        
        # Use a clear hover to avoid dragging the box.
        # We use place_at as the goal for pick_for to plan the grasp.
        open_place = place_at(open_xy, z=knob_z, hover=knob_z + 0.05)
        
        # Grasp the knob. 'at=auto' should handle mid-height for knobs.
        held, why = pick_for(r, knob, open_place)
        if held is None:
            return s.fail(why)
        
        # Use put to slide it. put handles the carry and descent.
        # Since the knob is already at knob_z, put will move it horizontally.
        why = put(r, held, open_place)
        if why:
            return s.fail(why)

    # --- Phase 3: Extract the block ---
    with step(r, 'get_block') as s:
        sc = see(r)
        # The block is the one that isn't the box or the pedestal.
        block = None
        for b in sc.all(kind='block'):
            if b.id != box.id and b.id != pedestal.id:
                block = b
                break
        
        if block is None:
            return s.fail('perception')
        
        # Target: place the block on the pedestal.
        # Align the block's faces with the pedestal's.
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
        # Re-find the knob/lid in the current scene.
        knob_now, box_now, knob_xy_now = find_knob_and_box(sc)
        if knob_now is None:
            return s.fail('perception')
            
        # Slide the knob back to its original closed position.
        # We use the original knob_xy for the closed state.
        close_place = place_at(knob_xy, z=knob_z, hover=knob_z + 0.05)
        
        held, why = pick_for(r, knob_now, close_place)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, close_place)
        if why:
            return s.fail(why)

    return None

