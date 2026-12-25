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
        # The lid is typically seen as a 'lid' kind (plate with knob).
        lid = sc.find('lid')
        if lid is None:
            # Fallback: search for a block with a protrusion.
            blocks = sc.all('block')
            for b in blocks:
                try:
                    if protrusions(b):
                        lid = b
                        break
                except:
                    continue
            if lid is None:
                return s.fail('perception')
        
        # The pedestal is a small square block.
        # In the initial look, the target block is hidden, so the smallest 
        # block (excluding the lid) is the pedestal.
        all_blocks = sc.all('block')
        pedestal_candidates = [b for b in all_blocks if b != lid]
        if not pedestal_candidates:
            pedestal_candidates = all_blocks
            
        if not pedestal_candidates:
            return s.fail('perception')
        
        # Pedestal is ~3.5cm, box is ~11cm.
        pedestal = min(pedestal_candidates, key=lambda b: b.length * b.width)
        s.note(lid_id=lid.id, pedestal_id=pedestal.id)

    # Step 2: Slide the lid open.
    with step(r, 'open_lid') as s:
        if lid.kind == 'lid':
            # The lid slides along its long axis. The knob is at one end.
            # The sliding direction is from the center towards the knob.
            vec_knob = np.array(lid.knob.center) - np.array(lid.center)
            slide_dir = np.sign(np.dot(vec_knob, lid.axis)) * lid.axis
            
            # Manually construct the feature since the knob is on the top face,
            # not the side (protrusions() only finds side features).
            feat = Rec(
                center=lid.knob.center, 
                base=lid.knob.center, 
                normal=slide_dir, 
                az=np.arctan2(slide_dir[1], slide_dir[0]), 
                reach=lid.knob.radius, 
                width=lid.knob.radius * 2, 
                top=lid.knob.top, 
                bottom=lid.top, 
                z=lid.knob.top, 
                xyz=np.r_[lid.knob.center, lid.knob.top], 
                n=[]
            )
        else:
            # Fallback for blocks with protrusions
            prots = protrusions(lid)
            if not prots:
                return s.fail('perception')
            feat = prots[0]
        
        # Slide out. Use 10cm to ensure we reach the end stop.
        res, why = slide(r, lid, feat, 0.10)
        if res is None:
            return s.fail(why)
        
        # If the lid didn't move much, we likely tried to push it 'in' (already closed).
        # Try the opposite direction.
        if abs(res.moved) < 0.02:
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
        # Now that the lid is open, the target block should be visible.
        # It is a block and will be the smallest one that isn't the pedestal.
        all_blocks = sc.all('block')
        block_candidates = [b for b in all_blocks if b.id != pedestal.id]
        
        if not block_candidates:
            return s.fail('perception')
        
        block = min(block_candidates, key=lambda b: b.length * b.width)
        
        # Goal: place the block upright on the pedestal.
        # Align the block's faces with the pedestal's orientation.
        dest = place_on(pedestal, block, orient=('faces', pedestal.box.yaw))
        
        # Use 'mid' height to ensure the jaws are clear of the box walls.
        held, why = pick_for(r, block, dest, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Step 4: Slide the lid closed again.
    with step(r, 'close_lid') as s:
        # Slide back by the amount opened, plus a small offset to ensure it's fully closed.
        close_dist = -opened_dist - 0.01
        res, why = slide(r, lid, final_feat, close_dist)
        if res is None:
            # If closure fails, we return None as the block is on the pedestal,
            # but we log the failure.
            s.note(closure_failed=why)

    return None

