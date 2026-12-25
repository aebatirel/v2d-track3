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
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        
        # The pedestal is a block. The box might also be seen as a block.
        # The pedestal is significantly smaller (3-4cm) than the box (10-11cm).
        blocks = sc.all('block')
        if not blocks:
            return s.fail('perception')
        
        # Pedestal is the smallest block seen at the start.
        pedestal = min(blocks, key=lambda b: b.length * b.width)
        
        if lid is None:
            # In case the lid is categorized as a block, it would be the one with a knob.
            for b in blocks:
                if b == pedestal: continue
                try:
                    if protrusions(b):
                        lid = b
                        break
                except:
                    continue
            if lid is None:
                return s.fail('perception')
        
        s.note(lid_id=lid.id, pedestal_id=pedestal.id)

    # Step 2: Slide the lid open.
    with step(r, 'open_lid') as s:
        # Construction of the slide feature.
        # If lid is 'lid', we use its knob. If 'block', we use protrusions.
        if lid.kind == 'lid':
            # lid.center is the knob center.
            # The slide direction is along the lid's axis.
            # We try one direction, and if it doesn't move (end stop), we try the other.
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
            try:
                prots = protrusions(lid)
                if not prots:
                    return s.fail('perception')
                feat = prots[0]
            except:
                return s.fail('perception')
        
        # Try sliding.
        res, why = slide(r, lid, feat, 0.10)
        if res is None:
            return s.fail(why)
        
        # If the lid barely moved, it was likely closed and we pushed 'in'.
        if abs(res.moved) < 0.01:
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
        # The target block is a small block. The box might also be seen as a block.
        # We exclude the pedestal and the lid.
        blocks = sc.all('block')
        candidates = [b for b in blocks if b != pedestal and b != lid]
        
        if not candidates:
            return s.fail('perception')
        
        # The block inside the box is smaller than the box itself.
        block = min(candidates, key=lambda b: b.length * b.width)
        
        # Goal: place the block upright on top of the pedestal.
        # Use the pedestal's yaw for alignment.
        dest = place_on(pedestal, block, orient=('faces', pedestal.box.yaw))
        
        # Gripper pads should be clear of the box walls. 
        # Mid-height grasp usually works as the block is small (~2cm) and box wide (~9cm).
        held, why = pick_for(r, block, dest, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Step 4: Slide the lid closed again.
    with step(r, 'close_lid') as s:
        # Slide back by the amount it was opened, plus a small margin.
        close_dist = -opened_dist - 0.01
        res, why = slide(r, lid, final_feat, close_dist)
        if res is None:
            return s.fail(why)

    return None
