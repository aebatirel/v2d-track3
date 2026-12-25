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
            # Fallback: find the block the knob is nearest to
            lid = sc.find('block', near=knob.center, within=0.05)
            if lid is None:
                return s.fail('perception')

        # Find the box and pedestal.
        # The box is the largest part that is not the lid or knob.
        others = sc.all(kind=None, exclude=(lid, knob))
        if len(others) < 2:
            return s.fail('perception')
        
        # Box is generally the largest.
        box = max(others, key=lambda p: p.length)
        # Pedestal is a smaller block.
        pedestal = min([p for p in others if p.id != box.id], key=lambda p: p.length)
        
        if pedestal is None:
            return s.fail('perception')

        # Initial position of the knob for closing later.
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
        # We use a lower hover height to avoid 'unreachable' errors often caused by default heights.
        # Reference point of knob is its underside.
        z_knob = knob.grip.base if knob.grip else 0.04
        target_open_xy = initial_knob_center + slide_dir * 0.082
        
        # Use a very low hover to stay within the robot's reach limits.
        dest_open = place_at(target_open_xy, z=z_knob, hover=z_knob + 0.02)
        
        held, why = pick_for(r, knob, dest_open, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_open)
        if why:
            return s.fail(why)

    # Step 3: Fetch the block from inside
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # The target block is now visible. It's the small block not being the box, lid, or pedestal.
        candidates = [b for b in sc.all(kind='block') if b.id not in (box.id, lid.id, pedestal.id)]
        if not candidates:
            # Try finding any block that isn't the pedestal or box.
            candidates = [b for b in sc.all(kind='block') if b.id != box.id and b.id != pedestal.id]
            if not candidates:
                return s.fail('perception')
        
        # The block is the smallest of the candidates.
        block = min(candidates, key=lambda p: p.length)
        
        # Goal: Place the block on top of the pedestal.
        # Use orient=('faces', pedestal.box.yaw) to align if possible.
        dest_block = place_on(pedestal, block, orient=('faces', pedestal.box.yaw if pedestal.box else None))
        
        # Use at='top' or 'high' to ensure gripper clears the box walls.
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
        
        z_knob = knob.grip.base if knob.grip else 0.04
        dest_closed = place_at(initial_knob_center, z=z_knob, hover=z_knob + 0.02)
        
        held, why = pick_for(r, knob, dest_closed, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest_closed)
        if why:
            return s.fail(why)

    return None

