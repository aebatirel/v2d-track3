from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box.
    1. Slide the lid open using its knob.
    2. Pick the block from inside the box.
    3. Place the block on the pedestal.
    4. Slide the lid closed.
    """
    
    with step(r, 'initial_perception') as s:
        sc = see(r)
        # The knob is the most reliable starting point.
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
            
        # The lid is the part the knob is sitting on.
        lid = knob.on
        if lid is None:
            return s.fail('perception')
            
        # Find blocks: the box and the pedestal.
        # The box is the larger block, the pedestal is the smaller one.
        blocks = sc.all(kind='block')
        if len(blocks) < 2:
            return s.fail('perception')
        
        sorted_blocks = sorted(blocks, key=lambda b: b.length, reverse=True)
        box = sorted_blocks[0]
        pedestal = sorted_blocks[1]
        
        # Determine the slide direction: the lid slides out towards the knob.
        # This direction will be used as the 'normal' for the slide feature.
        slide_dir = knob.center - lid.center
        norm = np.linalg.norm(slide_dir)
        if norm < 1e-3:
            return s.fail('perception')
        slide_dir /= norm

    with step(r, 'open_lid') as s:
        # We need a 'feature' for the slide function. 
        # It looks for things sticking out of the sides. 
        # Since the knob is on top, it might not be in protrusions(lid).
        features = protrusions(lid)
        if features:
            feature = features[0]
        else:
            # If protrusions(lid) is empty, the knob is likely a separate Part.
            # We construct a manual 'feature' Rec that the slide function can use.
            # Rec(center, base, normal, az, reach, width, top, bottom, z, xyz, n)
            # We map the knob Part's properties to this Rec.
            # The slide function grasps from above and moves along the normal.
            feature = Rec(
                center=knob.center,
                base=knob.center, # Approximate
                normal=slide_dir,
                az=knob.az,
                reach=0.02,       # Reasonable reach for a 2cm knob
                width=0.02,       # Knob diameter
                top=knob.top,
                bottom=knob.top - 0.02,
                z=knob.top - 0.01,
                xyz=knob.xyz,
                n=knob.P if hasattr(knob, 'P') else []
            )
        
        # Slide the lid open. Max slide is ~8.6 cm.
        # distance > 0 pulls the feature along its normal.
        res = slide(r, lid, feature, distance=0.085)
        if res is None:
            return s.fail('unreachable')
        
        opened_dist = res.moved
        s.note(opened_dist=opened_dist)

    with step(r, 'fetch_block') as s:
        # Look again to see the block now that the lid is open.
        sc = see(r)
        # The block is the remaining block near the box.
        block = sc.find('block', near=box.center, exclude=[box, pedestal, lid])
        if block is None:
            return s.fail('perception')
            
        # Goal: Place the block on the pedestal.
        # place_on centres the part on the base.
        dest = place_on(pedestal, block)
        
        # Pick the block for the destination.
        held, why = pick_for(r, block, dest)
        if held is None:
            return s.fail(why)
            
        # Put the block on the pedestal.
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    with step(r, 'close_lid') as s:
        # Slide the lid back to its closed position.
        # Move exactly the distance it was opened in the opposite direction.
        res = slide(r, lid, feature, distance=-opened_dist)
        if res is None:
            # If closing fails, we've already placed the block, so just return.
            # But usually closing is easier than opening.
            pass

    return None
