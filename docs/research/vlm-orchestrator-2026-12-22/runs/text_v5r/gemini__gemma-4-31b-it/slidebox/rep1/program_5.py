from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open by its knob.
    2. Pick the block that stands inside the box.
    3. Place the block on the pedestal.
    4. Slide the lid closed again.
    
    Constraints:
    - Do not drag the box (move < 15mm).
    - The block must be centered and upright on the pedestal.
    - The lid must be fully closed.
    """
    
    # Step 1: Initial perception to identify the lid, the box, and the pedestal.
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        blocks = sc.all('block')
        
        # We expect at least two blocks: the box and the pedestal.
        # The box is significantly larger (10-11cm) than the pedestal (3-4cm).
        if len(blocks) < 2:
            return s.fail('perception')
            
        # Pedestal is the smaller block, box is the larger one.
        pedestal = min(blocks, key=lambda b: b.length * b.width)
        box = max(blocks, key=lambda b: b.length * b.width)
        
        if lid is None:
            # In case the lid was typed as a block, we search for it using protrusions.
            # But we already identified the box and pedestal.
            # Any other block might be the lid.
            others = [b for b in blocks if b != pedestal and b != box]
            if not others:
                return s.fail('perception')
            # The lid is the one with a knob.
            for b in others:
                try:
                    if protrusions(b):
                        lid = b
                        break
                except:
                    continue
            if lid is None:
                return s.fail('perception')
        
        s.note(lid_id=lid.id, box_id=box.id, pedestal_id=pedestal.id)

    # Step 2: Slide the lid open.
    with step(r, 'open_lid') as s:
        # We need a feature for the slide. If it's a 'lid' kind, we use the knob.
        if lid.kind == 'lid':
            knob = lid.knob
            # Use the lid's axis as the potential slide normal.
            # We try both directions since the knob is at one end.
            feat = Rec(center=knob.center, base=knob.center, normal=lid.axis, 
                       az=lid.axis[0], reach=knob.radius, width=knob.radius*2, 
                       top=knob.top, bottom=lid.top, z=knob.top, 
                       xyz=np.r_[knob.center, knob.top], n=[])
        else:
            # If it's a block, use the actual protrusions.
            try:
                prots = protrusions(lid)
                if not prots:
                    return s.fail('perception')
                feat = prots[0]
            except:
                return s.fail('perception')
        
        # Try sliding in the first direction.
        res, why = slide(r, lid, feat, 0.10)
        if res is None:
            return s.fail(why)
        
        # If the lid barely moved, it means we were pushing it 'in'. Try the other way.
        if abs(res.moved) < 0.01:
            feat.normal = -feat.normal
            res, why = slide(r, lid, feat, 0.10)
            if res is None:
                return s.fail(why)
        
        opened_dist = res.moved
        final_feat = res.feature
        s.note(opened_mm=opened_dist * 1000)

    # Step 3: Perceive and fetch the block from inside the box.
    with step(r, 'fetch_block') as s:
        sc = see(r)
        # The target block is the one that is not the box and not the pedestal.
        block = sc.find('block', exclude=[box, pedestal])
        if block is None:
            return s.fail('perception')
        
        # Goal: place the block upright on top of the pedestal, aligned with its faces.
        dest = place_on(pedestal, block, orient=('faces', pedestal.box.yaw))
        
        # Use a top-down grasp. Mid-height is usually sufficient as the gripper pads 
        # will fit inside the box walls (~8.6-9.4 cm wide box vs ~2 cm block).
        held, why = pick_for(r, block, dest, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Step 4: Slide the lid closed again.
    with step(r, 'close_lid') as s:
        # Use the feature position from the end of the opening slide.
        # Slide it back by the distance it was opened, plus a small margin to ensure closure.
        close_dist = -opened_dist - 0.01
        res, why = slide(r, lid, final_feat, close_dist)
        if res is None:
            return s.fail(why)

    return None
