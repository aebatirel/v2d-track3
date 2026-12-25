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
        # Identify the lid. It can be a 'lid' or a 'block' with a protrusion.
        lid = sc.find('lid')
        if lid is None:
            # Search for a block that has a protrusion (the knob).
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
        
        # The pedestal is a block. Among blocks that are not the lid, 
        # it is smaller than the box.
        blocks = sc.all('block')
        pedestal_candidates = [b for b in blocks if b != lid]
        if not pedestal_candidates:
            # If the box was not seen as a block, the only remaining block is the pedestal.
            # But we need to be careful.
            return s.fail('perception')
        
        # The pedestal is 3.2-3.8cm square. The box is ~11cm long.
        # The smallest block at the start (excluding the lid) is the pedestal.
        pedestal = min(pedestal_candidates, key=lambda b: b.length * b.width)
        
        s.note(lid_id=lid.id, pedestal_id=pedestal.id)

    # Step 2: Slide the lid open.
    with step(r, 'open_lid') as s:
        # Define the sliding feature.
        if lid.kind == 'lid':
            # The knob is at lid.center. The lid slides along its axis.
            # The direction to slide out is generally along lid.axis.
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
            prots = protrusions(lid)
            if not prots:
                return s.fail('perception')
            feat = prots[0]
        
        # Try sliding out. Use a distance that ensures it hits the stop.
        # If moved distance is small, we tried to push it 'in' (already closed).
        res, why = slide(r, lid, feat, 0.10)
        if res is None:
            return s.fail(why)
        
        if abs(res.moved) < 0.02:
            # Try the opposite direction.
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
        # The target block is the smallest part on the table that isn't the lid or pedestal.
        # Use all parts because the box might be 'rack', 'tray', or 'block'.
        all_parts = sc.all()
        candidates = [p for p in all_parts if p.id != lid.id and p.id != pedestal.id]
        
        if not candidates:
            return s.fail('perception')
        
        # The block is 2cm square. The box is ~11cm. The block will be the smallest.
        block = min(candidates, key=lambda p: p.length * p.width if hasattr(p, 'length') else 1.0)
        
        # Double check that we didn't just pick the pedestal or lid.
        if block.id == lid.id or block.id == pedestal.id:
            return s.fail('perception')
        
        # Goal: place the block upright on the pedestal.
        # Align block's faces with pedestal's box.yaw.
        dest = place_on(pedestal, block, orient=('faces', pedestal.box.yaw))
        
        # Pick the block. Use 'mid' height to avoid the box walls.
        held, why = pick_for(r, block, dest, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # Step 4: Slide the lid closed again.
    with step(r, 'close_lid') as s:
        # Slide back by the amount it was opened, plus a small offset to ensure it's closed.
        close_dist = -opened_dist - 0.01
        res, why = slide(r, lid, final_feat, close_dist)
        if res is None:
            # If closure fails, we still return None as the block is on the pedestal,
            # but we'll likely get 'not_closed'.
            s.note(closure_failed=why)

    return None

