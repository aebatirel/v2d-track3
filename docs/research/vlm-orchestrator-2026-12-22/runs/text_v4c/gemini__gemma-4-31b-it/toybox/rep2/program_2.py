from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Remove the lid from a toy box, put a toy block into the box, and put the lid back on.
    The box must not be dragged (moved < 15mm). 
    The lid must be aligned with the box to fit the skirt.
    """

    # The box is a square box, ~8cm wide and ~4.5cm tall.
    # Based on the API, it is too short to be a 'tray' (which needs > 9cm)
    # and will be seen as a 'block'.
    # The toy block is also a 'block', but much smaller (~2.5cm).
    # The lid is identified as a 'lid' because of its knob.

    # 1. Identify and remove the lid
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        blocks = sc.all('block')
        if not blocks or lid is None:
            return s.fail('perception')
        
        # The box is the largest block.
        box = max(blocks, key=lambda b: b.radius if b.radius else 0)
        
        # Place the lid aside to clear the box.
        # 0.15m is a safe distance.
        dest_lid_aside = place_aside(r, lid, dist=0.15)
        if dest_lid_aside is None:
            return s.fail('perception')
        
        # Pick the lid by its knob.
        held_lid, why = pick_for(r, lid, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)
        
        # Put the lid down.
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # 2. Put the toy block in the box
    with step(r, 'put_block') as s:
        sc = see(r)
        # Update objects since they might have shifted slightly.
        lid = sc.find('lid')
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception')
        
        # Re-identify box and toy block.
        # Box is the largest; toy block is the smallest.
        box = max(blocks, key=lambda b: b.radius if b.radius else 0)
        toy_block = min([b for b in blocks if b != box], key=lambda b: b.radius if b.radius else 0, default=None)
        
        if toy_block is None:
            return s.fail('perception')
        
        # The box is not a 'tray', so we use place_at.
        # We center the block at the box's center.
        # Reference point is underside, so z = 0.004 (box floor thickness).
        # Hover height is above the box rim (box.top).
        dest_block = place_at(box.center, z=0.004, hover=box.top + 0.05)
        
        held_block, why = pick_for(r, toy_block, dest_block)
        if held_block is None:
            return s.fail(why)
        
        why = put(r, held_block, dest_block)
        if why:
            return s.fail(why)

    # 3. Replace the lid
    with step(r, 'replace_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        blocks = sc.all('block')
        if not blocks or lid is None:
            return s.fail('perception')
        
        box = max(blocks, key=lambda b: b.radius if b.radius else 0)
        
        # To align the lid's skirt with the square box, 
        # the lid's long axis must be parallel to the box's long axis.
        if box.axis is not None:
            box_axis_az = math.atan2(box.axis[1], box.axis[0])
        else:
            # Fallback: use the center-to-base azimuth if axis is missing
            box_axis_az = box.az if box.az is not None else 0.0
        
        # place_on puts the reference point (lid plate underside) on box.top.
        # depth=0.007 is the depth of the skirt hanging inside the box.
        dest_lid_back = place_on(box, lid, depth=0.007, orient=('axis', box_axis_az))
        
        held_lid, why = pick_for(r, lid, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
        
        # Put the lid back carefully. 
        # Because of the skirt, the put() descent will be compliant if we use a 
        # decent descent speed and a slight gap.
        why = put(r, held_lid, dest_lid_back)
        if why:
            return s.fail(why)

    return None

