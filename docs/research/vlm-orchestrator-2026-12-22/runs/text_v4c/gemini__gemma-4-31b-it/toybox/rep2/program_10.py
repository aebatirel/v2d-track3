from lib4 import *
import math

def find_box(sc):
    """Find the box: it's either a large block or a tray."""
    # The box is roughly 8cm square.
    blocks = sc.all('block')
    if blocks:
        # The box is the largest block.
        largest_block = max(blocks, key=lambda b: b.radius if b.radius else 0)
        if largest_block.radius > 0.03:
            return largest_block
    # If no large block, check for a tray.
    tray = sc.find('tray')
    if tray:
        return tray
    return None

def find_toy(sc):
    """Find the toy block: it's a small block."""
    blocks = sc.all('block')
    if not blocks:
        return None
    # The toy is the smallest block.
    smallest_block = min(blocks, key=lambda b: b.radius if b.radius else 1.0)
    # Ensure it's actually small (toy block is ~2.5cm, radius ~1.25cm).
    if smallest_block.radius < 0.03:
        return smallest_block
    return None

def run(r, sk, **options):
    """
    Task: Remove the lid from a toy box, put a toy block into the box, and put the lid back on.
    The box is not fixed, so we must avoid dragging it.
    """

    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc0 = see(r)
        lid0 = sc0.find('lid')
        toy0 = find_toy(sc0)
        
        if lid0 is None or toy0 is None:
            # If the lid is on the box, the box might be hidden.
            # We identify the lid and the toy first.
            if lid0 is None or toy0 is None:
                return s.fail('perception')
        
        # Since the lid is resting on the box, its center is the box's center.
        box_center_init = lid0.center

    # 2. Remove Lid
    with step(r, 'remove_lid') as s:
        # Find a reachable place to put the lid aside.
        dest_lid_aside = None
        for d in [0.12, 0.15, 0.10, 0.08]:
            dest_lid_aside = place_aside(r, lid0, dist=d, scene=sc0, clear_r=0.03)
            if dest_lid_aside:
                break
        
        if dest_lid_aside is None:
            return s.fail('perception')
        
        held_lid, why = pick_for(r, lid0, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # 3. Put Toy Block in the Box
    with step(r, 'put_block') as s:
        # Look again to see the box now that the lid is gone.
        sc1 = see(r)
        box1 = find_box(sc1)
        toy1 = find_toy(sc1)
        
        if box1 is None or toy1 is None:
            # Fallback: use the initial lid center if the box isn't clearly seen as a block/tray.
            if box1 is None:
                # Create a dummy Part to represent the box location for place_in.
                # However, place_in needs a Part. If not found, we use place_at.
                box_center = box_center_init
                dest_block = place_at(box_center, z=0.004, hover=0.07, descent_speed=0.01)
            else:
                return s.fail('perception')
        else:
            # Use place_in for the box container.
            # Box floor is 4mm thick, but we target the bottom.
            dest_block = place_in(box1, toy1, floor=0.004, hover=0.07, descent_speed=0.01)
        
        if toy1 is None:
            return s.fail('perception')

        held_block, why = pick_for(r, toy1, dest_block, at='mid', retries=3)
        if held_block is None:
            return s.fail(why)
        
        # Compliant=True is critical to avoid dragging the box.
        why = put(r, held_block, dest_block, compliant=True)
        if why:
            return s.fail(why)

    # 4. Replace Lid
    with step(r, 'replace_lid') as s:
        sc2 = see(r)
        lid = sc2.find('lid')
        box2 = find_box(sc2)
        
        if lid is None or box2 is None:
            # Fallback for lid: it might be seen as a block now.
            if lid is None:
                blocks2 = sc2.all('block')
                if not blocks2:
                    return s.fail('perception')
                # The lid is the largest remaining block (toy is in box).
                lid = max(blocks2, key=lambda b: b.radius if b.radius else 0)
                lid.kind = 'lid' # Treat as lid for pick_for (knob grasp).
            
            if box2 is None:
                # Fallback for box: use initial center.
                # We create a dummy for place_on, or use place_at.
                box_center = box_center_init
                # Box top is ~4.4cm.
                dest_lid_back = place_at(box_center, z=0.044, hover=0.07, 
                                         orient=('axis', 0.0), descent_speed=0.005)
            else:
                # Use place_on for the box rim.
                dest_lid_back = place_on(box2, lid, orient=('axis', box2.az), gap=0.0, hover=0.07, descent_speed=0.005)
        else:
            # Use place_on for the box rim.
            dest_lid_back = place_on(box2, lid, orient=('axis', box2.az), gap=0.0, hover=0.07, descent_speed=0.005)
        
        # Try to pick the lid. If unreachable, try a 90-deg offset orientation.
        held_lid, why = pick_for(r, lid, dest_lid_back, retries=3)
        if held_lid is None:
            # Attempt alternative orientation to solve 'later_unreachable'.
            if box2:
                dest_lid_alt = place_on(box2, lid, orient=('axis', box2.az + math.pi/2), gap=0.0, hover=0.07, descent_speed=0.005)
            else:
                dest_lid_alt = place_at(box_center_init, z=0.044, hover=0.07, 
                                        orient=('axis', math.pi/2), descent_speed=0.005)
            held_lid, why = pick_for(r, lid, dest_lid_alt, retries=3)
            if held_lid is None:
                return s.fail(why)
            dest_lid_back = dest_lid_alt
        
        # Put lid back. Compliant=True and longer wait to ensure it seats properly.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.6)
        if why:
            return s.fail(why)

    return None
