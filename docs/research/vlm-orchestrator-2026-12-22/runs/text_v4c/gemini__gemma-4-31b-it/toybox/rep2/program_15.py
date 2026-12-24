from lib4 import *
import math

def find_box(sc, exclude=()):
    """
    Identify the toy box. It's either a 'tray' or the largest 'block' that isn't the toy or lid.
    """
    tray = sc.find('tray')
    if tray and tray not in exclude:
        return tray
    
    blocks = sc.all('block')
    candidates = [b for b in blocks if b not in exclude]
    if candidates:
        # Box is approx 8cm square (radius ~4cm), toy is ~2.5cm, lid is ~10cm.
        # We filter by radius and exclude the lid if it's also a block.
        # The box should be the one with radius around 0.035-0.045.
        # If there's only one candidate left after excluding the toy/lid, it's the box.
        largest_block = max(candidates, key=lambda b: b.radius if b.radius else 0)
        if largest_block.radius > 0.03:
            return largest_block
    return None

def find_toy(sc, exclude=()):
    """
    Identify the toy block: the smallest block on the table.
    """
    blocks = sc.all('block')
    candidates = [b for b in blocks if b not in exclude]
    if not candidates:
        return None
    smallest_block = min(candidates, key=lambda b: b.radius if b.radius else 1.0)
    if smallest_block.radius < 0.035:
        return smallest_block
    return None

def run(r, sk, **options):
    """
    Task: Remove the lid from a toy box, put a toy block into the box, and put the lid back on.
    """
    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc0 = see(r)
        lid0 = sc0.find('lid')
        # The toy is the small block.
        toy0 = find_toy(sc0, exclude=[lid0] if lid0 else [])
        
        if lid0 is None or toy0 is None:
            return s.fail('perception')
        
        # Save box info from the lid's initial position.
        box_center_init = lid0.center
        box_az_init = lid0.az if lid0.az is not None else 0.0

    # 2. Remove Lid
    with step(r, 'remove_lid') as s:
        # Try a few different distances for place_aside to avoid 'unreachable' or 'perception' failures.
        dest_lid_aside = None
        for d in [0.10, 0.12, 0.08, 0.14]:
            dest_lid_aside = place_aside(r, lid0, dist=d, scene=sc0, clear_r=0.04)
            if dest_lid_aside:
                break
        
        if dest_lid_aside is None:
            return s.fail('perception')
        
        # Grasp the lid by the knob (default for 'lid' kind).
        held_lid, why = pick_for(r, lid0, dest_lid_aside, retries=2)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # 3. Put Toy Block in the Box
    with step(r, 'put_block') as s:
        sc1 = see(r)
        # Find the lid (now aside) and the toy.
        lid1 = sc1.find('lid')
        if lid1 is None:
            # Lid might be seen as a block when lying flat.
            blocks1 = sc1.all('block')
            candidates = [b for b in blocks1 if b.radius > 0.04]
            lid1 = max(candidates, key=lambda b: b.radius) if candidates else None
        
        # Find the box: it's the larger block left.
        box1 = find_box(sc1, exclude=[lid1, toy0])
        toy1 = find_toy(sc1, exclude=[box1, lid1])
        
        if toy1 is None:
            toy1 = toy0 # Fallback to initial perception
        
        if box1 is None:
            # Use initial estimate if the box isn't detected.
            class DummyBox:
                def __init__(self, center):
                    self.center = center
                    self.kind = 'block'
                    self.top = 0.045
                    self.radius = 0.04
            box1 = DummyBox(box_center_init)
            
        if box1.kind == 'tray':
            dest_block = place_in(box1, toy1, floor=0.004, clear_over=0.05, descent_speed=0.015)
        else:
            # Use place_at for a block-kind box, ensuring it clears the walls.
            dest_block = place_at(box1.center, z=0.004, hover=0.08, 
                                  clear=[(box1.center, box1.radius, box1.top)], 
                                  descent_speed=0.015)
        
        # Use 'mid' for a secure grasp on the small cube.
        held_block, why = pick_for(r, toy1, dest_block, at='mid', retries=2)
        if held_block is None:
            return s.fail(why)
        
        # Compliant descent is crucial to avoid pushing the box.
        why = put(r, held_block, dest_block, compliant=True, wait=0.4)
        if why:
            return s.fail(why)

    # 4. Replace Lid
    with step(r, 'replace_lid') as s:
        sc2 = see(r)
        lid2 = sc2.find('lid')
        if lid2 is None:
            blocks2 = sc2.all('block')
            candidates = [b for b in blocks2 if b.radius > 0.04]
            if not candidates:
                return s.fail('perception')
            lid2 = max(candidates, key=lambda b: b.radius)
            # Manually set kind to 'lid' so place_on treats it as one.
            lid2.kind = 'lid'
            
        box2 = find_box(sc2, exclude=[lid2])
        if box2 is None:
            class DummyBox:
                def __init__(self, center, az):
                    self.center = center
                    self.az = az
                    self.top = 0.045
            box2 = DummyBox(box_center_init, box_az_init)
        
        box_az = box2.az if box2.az is not None else box_az_init
        
        # The lid's skirt depth is 7mm. align it with box azimuth.
        dest_lid_back = place_on(box2, lid2, depth=0.007, clear_over=0.05, 
                                 orient=('axis', box_az), descent_speed=0.01)
        
        held_lid, why = pick_for(r, lid2, dest_lid_back, retries=2)
        if held_lid is None:
            # Try an alternative orientation (quarter turn) if first grasp fails reachability.
            alt_az = box_az + math.pi/2
            dest_lid_back = place_on(box2, lid2, depth=0.007, clear_over=0.05, 
                                     orient=('axis', alt_az), descent_speed=0.01)
            held_lid, why = pick_for(r, lid2, dest_lid_back, retries=2)
            if held_lid is None:
                return s.fail(why)
        
        # Compliant descent to let the skirt slide into the opening without moving the box.
        why = put(r, held_lid, dest_lid_back, compliant=True, wait=0.6)
        if why:
            return s.fail(why)

    return None

