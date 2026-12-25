from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Pick the block that stands inside the box.
    3. Place the block on the pedestal.
    4. Slide the lid closed again.
    """

    # Step 1: Initial perception to identify the lid and the pedestal.
    with step(r, 'initial_perception') as s:
        sc = see(r)
        # The lid is either a 'lid' or a 'block' with a protrusion.
        lid = sc.find('lid')
        blocks = sc.all('block')
        
        if lid is None:
            # Search for a block that has a protrusion (the knob).
            for b in blocks:
                try:
                    if protrusions(b):
                        lid = b
                        break
                except:
                    continue
            if lid is None:
                return s.fail('perception')
        
        # The pedestal is a block. At the start, it's the smallest block that isn't the lid.
        pedestal_candidates = [b for b in blocks if b != lid]
        if not pedestal_candidates:
            return s.fail('perception')
        pedestal = min(pedestal_candidates, key=lambda b: b.length * b.width)
        
        s.note(lid_id=lid.id, pedestal_id=pedestal.id)

    # Step 2: Slide the lid open.
    with step(r, 'open_lid') as s:
        # Define the sliding feature.
        if lid.kind == 'lid':
            # Manually construct a Rec for the knob since protrusions() requires a 'block'.
            # The knob is at lid.center (the knob's center) in the 'lid' record.
            # The lid slides along its axis.
            normal = lid.axis
            feat = Rec(
                center=lid.center, 
                base=lid.center, 
                normal=normal, 
                az=np.arctan2(normal[1], normal[0]), 
                reach=lid.knob.radius, 
                width=lid.knob.radius * 2, 
                top=lid.knob.top, 
                bottom=lid.top, 
                z=lid.knob.top, 
                xyz=np.r_[lid.center, lid.knob.top], 
                n=[]
            )
        else:
            # For a block, we use the library's protrusions.
            prots = protrusions(lid)
            if not prots:
                return s.fail('perception')
            feat = prots[0]
        
        # Try sliding out. We use a distance slightly larger than the max open distance (8.6cm).
        # If the lid is already partially open or we push the wrong way, 
        # the 'resistance' stop should prevent dragging the box too much.
        res, why = slide(r, lid, feat, 0.10)
        if res is None:
            return s.fail(why)
        
        # If the lid barely moved, it might be because we tried to slide it 'in' (closed).
        if abs(res.moved) < 0.015:
            feat.normal = -feat.normal
            feat.az = np.arctan2(feat.normal[1], feat.normal[0])
            res, why = slide(r, lid, feat, 0.10)
            if res is None:
                return s.fail(why)
        
        opened_dist = res.moved
        final_feat = res.feature
        s.note(opened_mm=opened_dist * 1000)

    # Step 3: Perceive and fetch the block from inside the box.
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # The target block is a small block. The box itself might be seen as a 'block' or 'rack'.
        # The pedestal is still there.
        blocks = sc.all('block')
        # Exclude the pedestal and the lid.
        candidates = [b for b in blocks if b != pedestal and b != lid]
        
        # If the block is visible, it will be the smallest block remaining.
        if not candidates:
            # Sometimes the box is categorized as 'rack'. We should look for any block that isn't the pedestal.
            candidates = [b for b in blocks if b != pedestal]
            if not candidates:
                return s.fail('perception')
        
        # The block inside the box is the smallest of the candidate blocks.
        block = min(candidates, key=lambda b: b.length * b.width)
        
        # Ensure we aren't picking the pedestal.
        if block == pedestal:
            return s.fail('perception')
        
        # Goal: place the block upright on the pedestal.
        # The pedestal has a box.yaw we can use for alignment.
        dest = place_on(pedestal, block, orient=('faces', pedestal.box.yaw))
        
        # Pick the block. Using 'mid' height grasp to avoid hitting box walls.
        held, why = pick_for(r, block, dest, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Step 4: Slide the lid closed again.
    with step(r, 'close_lid') as s:
        # Slide back by the amount it was opened, with a small overlap to ensure closure.
        close_dist = -opened_dist - 0.01
        res, why = slide(r, lid, final_feat, close_dist)
        if res is None:
            return s.fail(why)

    return None
