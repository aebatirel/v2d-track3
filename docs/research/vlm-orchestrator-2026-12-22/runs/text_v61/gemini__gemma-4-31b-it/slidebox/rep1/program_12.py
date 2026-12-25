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
        
        # The box might be seen as a block or a tray.
        # The pedestal is always a block.
        blocks = sc.all(kind='block')
        trays = sc.all(kind='tray')
        all_containers = blocks + trays
        
        if len(all_containers) < 2:
            # At least box and pedestal must be visible.
            return s.fail('perception')
        
        # Box is the largest; pedestal is the smaller block.
        box = max(all_containers, key=lambda p: p.length)
        pedestal = min([p for p in all_containers if p.id != box.id], key=lambda p: p.length)
        
        # Reference point for a knob's place is the middle of its underside (the base).
        # The API says knob.grip contains the 'base' height.
        z_knob_base = knob.grip.base
        z_knob_hover = z_knob_base + 0.05  # Safe height to avoid rails
        
        # Save initial position for closing the lid.
        orig_knob_center = np.array(knob.center)

    # Step 2: Slide the lid open
    with step(r, 'open_lid') as s:
        # The lid slides along the box's long axis.
        # The knob is located at the end that slides out.
        diff = np.array(knob.center) - np.array(box.center)
        slide_dir = box.axis if np.dot(diff, box.axis) > 0 else -box.axis
        
        # Lid slides out approximately 8 cm.
        open_xy = orig_knob_center + slide_dir * 0.082
        
        dest_open = place_at(open_xy, z=z_knob_base, hover=z_knob_hover)
        
        held, why = pick_for(r, knob, dest_open)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_open)
        if why:
            return s.fail(why)

    # Step 3: Fetch the block from inside
    with step(r, 'fetch_block') as s:
        # Look again to see the block now that the lid is open.
        sc = see(r)
        # Find the small block that is not the box or the pedestal.
        candidates = [b for b in sc.all(kind='block') if b.id != box.id and b.id != pedestal.id]
        if not candidates:
            return s.fail('perception')
        
        # The target block is the small square block.
        block = min(candidates, key=lambda p: p.length)
        
        # Goal: Place the block on top of the pedestal.
        dest_block = place_on(pedestal, block)
        
        # Use at='top' to ensure the gripper clears the box walls.
        held, why = pick_for(r, block, dest_block, at='top')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_block)
        if why:
            return s.fail(why)

    # Step 4: Slide the lid closed
    with step(r, 'close_lid') as s:
        # Find the knob's current position.
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # Slide the lid back to its original starting position.
        dest_closed = place_at(orig_knob_center, z=z_knob_base, hover=z_knob_hover)
        
        held, why = pick_for(r, knob, dest_closed)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_closed)
        if why:
            return s.fail(why)

    return None

