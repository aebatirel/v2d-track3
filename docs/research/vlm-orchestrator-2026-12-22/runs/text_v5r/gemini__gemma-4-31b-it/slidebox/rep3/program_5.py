from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Identify the lid, the box (tray), and the pedestal.
    2. Slide the lid open by its knob. To avoid dragging the box, use a very small lift.
    3. Pick the block from inside the box and place it on the pedestal.
    4. Slide the lid closed again.
    """

    # Constants from task description
    LID_OPEN_DIST = 0.082  # Lid slides out 7.8-8.6 cm
    LID_THICKNESS = 0.004   # 4 mm

    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        # The box is described as low, long, and wide; it matches the 'tray' definition.
        # If not found as 'tray', it's the largest 'block'.
        tray = sc.find('tray')
        blocks = sc.all('block')
        
        if lid is None:
            return s.fail('perception')
        
        if tray is None:
            if not blocks:
                return s.fail('perception')
            # The box is the largest object in the scene (among blocks).
            tray = max(blocks, key=lambda b: b.length)
        
        # The pedestal is a block, smaller than the box.
        # At the start, the target block is hidden.
        pedestals = [b for b in blocks if b.id != (tray.id if tray in blocks else None)]
        if not pedestals:
            return s.fail('perception')
        pedestal = max(pedestals, key=lambda b: b.length)
        
        # Store initial lid center and reference z for closing.
        # API: lid.center is the knob center.
        lid_start_center = np.array(lid.center)
        # Lid reference point is the middle of the underside.
        # lid.knob['base_top'] is the plate's top surface.
        ref_z = lid.knob['base_top'] - LID_THICKNESS

    # Determine the slide direction.
    # The lid slides out over the end nearest the knob.
    # The vector from tray center to lid (knob) center points in the opening direction.
    tray_center = np.array(tray.center)
    vec = lid_start_center - tray_center
    slide_direction = vec / np.linalg.norm(vec)

    with step(r, 'open_lid') as s:
        open_xy = lid_start_center + slide_direction * LID_OPEN_DIST
        open_place = place_at(open_xy, z=ref_z)
        
        # Use a very small lift to prevent tilting the box (which isn't fixed).
        held_lid, why = pick_for(r, lid, open_place, lift=0.002)
        if held_lid is None:
            return s.fail(why)
        
        # Linear movement to slide the lid out.
        # place.poses(held_lid)[0] gives the pose for the reference point.
        move_object(r, held_lid, open_place.poses(held_lid)[0], T=2.0)
        
        # Release the lid and fold away.
        let_go(r, held_lid)

    with step(r, 'get_block') as s:
        # Look again to find the revealed target block.
        sc = see(r)
        all_blocks = sc.all('block')
        target_block = None
        for b in all_blocks:
            # Target block is small (approx 2cm square) and distinct from pedestal/box.
            if b.id != pedestal.id and b.id != (tray.id if tray in all_blocks else None) and b.length < 0.04:
                target_block = b
                break
        
        if target_block is None:
            return s.fail('perception')
            
        # Place the block upright on the pedestal.
        dest = place_on(pedestal, target_block)
        held_block, why = pick_for(r, target_block, dest)
        if held_block is None:
            return s.fail(why)
            
        why_put = put(r, held_block, dest)
        if why_put:
            return s.fail(why_put)

    with step(r, 'close_lid') as s:
        # Look again to find the open lid.
        sc = see(r)
        lid_open = sc.find('lid')
        if lid_open is None:
            return s.fail('perception')

        # Target is the original closed center.
        closed_place = place_at(lid_start_center, z=ref_z)
        
        # Grasp the lid again and slide it closed.
        held_lid_close, why = pick_for(r, lid_open, closed_place, lift=0.002)
        if held_lid_close is None:
            return s.fail(why)
            
        move_object(r, held_lid_close, closed_place.poses(held_lid_close)[0], T=2.0)
        
        let_go(r, held_lid_close)

    return None
