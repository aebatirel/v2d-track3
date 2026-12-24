from lib4 import *
import math

def run(r, sk, **options):
    """
    Task: Remove the lid from a toy box, put a toy block into the box, and put the lid back on.
    The box must not be dragged (moved < 15mm). 
    The lid must be aligned with the box to fit the skirt.
    """

    # 1. Identify and remove the lid
    # At the start, the box is under the lid and may not be seen.
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Place the lid aside to clear the box.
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
        # Now that the lid is gone, the box should be visible.
        sc = see(r)
        
        # The box might be seen as a 'tray' or a 'block'.
        box = sc.find('tray')
        if box is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            # The box is the largest block.
            box = max(blocks, key=lambda b: b.radius if b.radius else 0)
        
        # The toy block is the small block that is not the box.
        blocks = sc.all('block')
        toy_block = None
        for b in blocks:
            if id(b) != id(box):
                if toy_block is None or b.radius < toy_block.radius:
                    toy_block = b
        
        if toy_block is None:
            return s.fail('perception')
        
        # Set a target for the block. 
        # Reference point is underside. Box floor is 4mm thick.
        if box.kind == 'tray':
            dest_block = place_in(box, toy_block, floor=0.004, descent_speed=0.01)
        else:
            # box.top is the rim height. 
            dest_block = place_at(box.center, z=0.004, hover=box.top + 0.05, descent_speed=0.01)
        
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
        if lid is None:
            return s.fail('perception')
        
        # Find the box again.
        box = sc.find('tray')
        if box is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            box = max(blocks, key=lambda b: b.radius if b.radius else 0)
        
        # To align the lid's skirt with the square box, the lid's axis must be parallel to the box's.
        if box.axis is not None:
            box_axis_az = math.atan2(box.axis[1], box.axis[0])
        elif box.az is not None:
            box_axis_az = box.az
        else:
            box_axis_az = 0.0
        
        # place_on puts the reference point (lid plate underside) on box.top.
        # depth=0.007 is the depth of the skirt hanging inside the box.
        # we use a slow descent_speed to avoid shifting the box.
        dest_lid_back = place_on(box, lid, depth=0.007, orient=('axis', box_axis_az), descent_speed=0.01)
        
        held_lid, why = pick_for(r, lid, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
        
        # Put the lid back.
        why = put(r, held_lid, dest_lid_back)
        if why:
            return s.fail(why)

    return None
