from lib4 import *
import math

def find_box(sc, exclude=()):
    """
    Identify the toy box. It's likely a 'tray' or the largest 'block' among remaining parts.
    """
    tray = sc.find('tray')
    if tray:
        return tray
    
    # Filter out excluded parts
    exclude_ids = [id(e) for e in exclude]
    blocks = [b for b in sc.all('block') if id(b) not in exclude_ids]
    if blocks:
        # Box is roughly 8cm square (radius ~4cm), toy is ~2.5cm.
        largest_block = max(blocks, key=lambda b: b.radius if b.radius else 0)
        if largest_block.radius > 0.03:
            return largest_block
    return None

def find_toy(sc, exclude=()):
    """
    Identify the toy block: the smallest block on the table.
    """
    exclude_ids = [id(e) for e in exclude]
    blocks = [b for b in sc.all('block') if id(b) not in exclude_ids]
    if not blocks:
        return None
    # The toy is the smallest block among candidates.
    smallest_block = min(blocks, key=lambda b: b.radius if b.radius else 1.0)
    if smallest_block.radius < 0.035:
        return smallest_block
    return None

def run(r, sk, **options):
    """
    Task: Remove the lid from a toy box, put a toy block into the box, and put the lid back on.
    The initial 'lid' part detected by see(r) includes the box underneath it.
    """

    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc0 = see(r)
        # Initially, the lid is on the box. The see(r) function typically 
        # identifies this assembly as a single 'lid' part.
        lid0 = sc0.find('lid')
        
        # The toy block is the other object on the table.
        toy0 = find_toy(sc0, exclude=[lid0] if lid0 else [])
        
        if lid0 is None or toy0 is None:
            return s.fail('perception')
        
        # The box's center is approximately the same as the lid's center
        # because the knob is centered on the lid, and the lid on the box.
        box_center_init = lid0.center
        box_az_init = lid0.az if lid0.az is not None else 0.0

    # 2. Remove Lid
    with step(r, 'remove_lid') as s:
        # Move the lid aside to reveal the box.
        dest_lid_aside = None
        for d in [0.14, 0.12, 0.10]:
            dest_lid_aside = place_aside(r, lid0, dist=d, scene=sc0, clear_r=0.05)
            if dest_lid_aside:
                break
        
        if dest_lid_aside is None:
            return s.fail('perception')
        
        held_lid, why = pick_for(r, lid0, dest_lid_aside, retries=2)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # 3. Put Toy Block in the Box
    with step(r, 'put_block') as s:
        # Now the box should be visible as a separate part.
        sc1 = see(r)
        # The lid is now aside; exclude it to find the box.
        lid1 = sc1.find('lid')
        box1 = find_box(sc1, exclude=[lid1] if lid1 else [])
        toy1 = find_toy(sc1, exclude=[box1] if box1 else [])
        
        if toy1 is None:
            toy1 = toy0 # Fallback
        if box1 is None:
            # If not seen, we use the initial estimate from the lid's position.
            # We create a dummy block to use with place_at.
            class DummyBox:
                def __init__(self, center):
                    self.center = center
                    self.kind = 'block'
            box1 = DummyBox(box_center_init)
            
        if box1.kind == 'tray':
            dest_block = place_in(box1, toy1, floor=0.004, clear_over=0.05, descent_speed=0.015)
        else:
            dest_block = place_at(box1.center, z=0.004, hover=0.08, descent_speed=0.015)
        
        held_block, why = pick_for(r, toy1, dest_block, at='mid', retries=2)
        if held_block is None:
            return s.fail(why)
        
        # Compliant=True prevents shifting the box if the block hits the rim.
        why = put(r, held_block, dest_block, compliant=True, wait=0.4)
        if why:
            return s.fail(why)

    # 4. Replace Lid
    with step(r, 'replace_lid') as s:
        sc2 = see(r)
        lid2 = sc2.find('lid')
        # The lid might be seen as a block when lying flat on the table.
        if lid2 is None:
            blocks2 = sc2.all('block')
            # Exclude the toy inside the box and the box itself.
            # The lid is generally the largest block remaining.
            candidates = [b for b in blocks2 if b.radius > 0.04]
            if not candidates:
                return s.fail('perception')
            lid2 = max(candidates, key=lambda b: b.radius)
            lid2.kind = 'lid' # Force it to lid for place_on logic
            
        box2 = find_box(sc2, exclude=[lid2])
        if box2 is None:
            # Use initial estimate if the box moved or wasn't seen clearly.
            class DummyBox:
                def __init__(self, center, az):
                    self.center = center
                    self.az = az
                    self.top = 0.045
            box2 = DummyBox(box_center_init, box_az_init)
        
        # Use the box's current azimuth for alignment.
        box_az = box2.az if box2.az is not None else box_az_init
        
        # depth=0.007 corresponds to the lid's skirt depth.
        dest_lid_back = place_on(box2, lid2, depth=0.007, clear_over=0.05, 
                                 orient=('axis', box_az), descent_speed=0.01)
        
        held_lid, why = pick_for(r, lid2, dest_lid_back, retries=2)
        if held_lid is None:
            # Try a 90-degree rotation if the first grasp fails.
            alt_az = box_az + math.pi/2
            dest_lid_back = place_on(box2, lid2, depth=0.007, clear_over=0.05, 
                                     orient=('axis', alt_az), descent_speed=0.01)
            held_lid, why = pick_for(r, lid2, dest_lid_back, retries=2)
            if held_lid is None:
                return s.fail(why)
        
        # Compliant descent is critical for the skirt to enter without moving the box.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.6)
        if why:
            return s.fail(why)

    return None
