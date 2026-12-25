from lib61 import *
import numpy as np

def get_knob_part(sc):
    """
    Search for the knob. It might be seen as a separate 'knob' part 
    (when the lid is closed or mostly closed) or as part of a 'lid' part.
    """
    p = sc.find('knob')
    if p:
        return p
    p = sc.find('lid')
    if p:
        return p
    return None

def run(r, sk, **options):
    """
    Task: Fetch a block from a sliding-lid box and place it on a pedestal.
    1. Slide the lid open by its knob.
    2. Pick the block from inside the box.
    3. Place the block on the pedestal.
    4. Slide the lid closed again.
    """

    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        knob = get_knob_part(sc)
        if knob is None:
            return s.fail('perception')
        
        # The box is the part the knob is on, or the largest block.
        box = knob.on
        if box is None:
            box = sc.find('block', exclude=[knob])
            if box is None:
                return s.fail('perception')
        
        # Pedestal is the other block on the table.
        pedestal = sc.find('block', exclude=[box, knob])
        if pedestal is None:
            return s.fail('perception')

        # Store the initial knob position for closing later.
        # For a 'knob' part, .center is the knob center.
        # For a 'lid' part, we use the knob record's center.
        if knob.kind == 'knob':
            initial_knob_center = np.array(knob.center)
        else:
            # knob is a 'lid' part
            initial_knob_center = np.array(knob.knob.center)

    # Determine the sliding direction along the box's long axis.
    # The lid slides out over the end where the knob is.
    if box.axis is None:
        # Fallback if axis is not determined: use the vector from box to knob.
        diff = initial_knob_center - np.array(box.center)
        slide_dir = diff / np.linalg.norm(diff)
    else:
        # Use the box's long axis and the sign of the projection to the knob.
        proj = np.dot(initial_knob_center - np.array(box.center), box.axis)
        slide_dir = box.axis * np.sign(proj)

    # 2. Slide the lid open
    with step(r, 'open_lid') as s:
        sc = see(r)
        knob = get_knob_part(sc)
        if knob is None:
            return s.fail('perception')
        
        # Target position for the knob: slide out ~8 cm.
        target_knob_center = initial_knob_center + slide_dir * 0.08
        z_ref = box.top

        # Place the reference point of the part.
        # If knob is 'knob' kind, ref is knob center.
        # If knob is 'lid' kind, ref is plate center.
        if knob.kind == 'knob':
            dest_open = place_at(target_knob_center, z=z_ref)
        else:
            # Adjust for the lid's reference point (plate center)
            ref_offset = np.array(knob.knob.center) - np.array(knob.center)
            dest_open = place_at(target_knob_center - ref_offset, z=z_ref)
        
        held, why = pick_for(r, knob, dest_open)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest_open)
        if why:
            return s.fail(why)

    # 3. Pick the block from the box
    with step(r, 'pick_block') as s:
        sc = see(r)
        # The block is a small block near the box center.
        # Need to update box/pedestal in case IDs changed or they moved slightly.
        box_now = sc.find('block', near=box.center)
        pedestal_now = sc.find('block', near=pedestal.center)
        
        block = sc.find('block', near=box_now.center if box_now else box.center, 
                        exclude=[box_now, pedestal_now])
        if block is None:
            # Try finding any small block that isn't the box or pedestal.
            block = sc.find('block', exclude=[box_now, pedestal_now])
            if block is None:
                return s.fail('perception')
        
        # Destination: centered on the pedestal.
        dest_ped = place_on(pedestal_now if pedestal_now else pedestal, block)
        
        held_b, why = pick_for(r, block, dest_ped)
        if held_b is None:
            return s.fail(why)
        
        why = put(r, held_b, dest_ped)
        if why:
            return s.fail(why)

    # 4. Slide the lid closed
    with step(r, 'close_lid') as s:
        sc = see(r)
        knob = get_knob_part(sc)
        if knob is None:
            return s.fail('perception')
        
        # Target position: return the knob to its initial center.
        target_knob_center = initial_knob_center
        z_ref = box.top

        if knob.kind == 'knob':
            dest_closed = place_at(target_knob_center, z=z_ref)
        else:
            ref_offset = np.array(knob.knob.center) - np.array(knob.center)
            dest_closed = place_at(target_knob_center - ref_offset, z=z_ref)
        
        held_k, why = pick_for(r, knob, dest_closed)
        if held_k is None:
            return s.fail(why)
        
        why = put(r, held_k, dest_closed)
        if why:
            return s.fail(why)

    return None


