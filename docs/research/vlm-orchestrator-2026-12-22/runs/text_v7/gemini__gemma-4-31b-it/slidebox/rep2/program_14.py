from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on a pedestal,
    and close the lid.
    
    Strategies:
    1. Identify the knob, the box assembly, and the pedestal.
    2. Use move_along with along_track to open the lid via the knob.
    3. Use a fresh look to find the block inside the now-open box.
    4. Use pick_for with at='top' to ensure the block is gripped high enough
       to clear the box walls during extraction.
    5. Use place_on with look=True to center the block on the pedestal.
    6. Slide the lid back to the closed position.
    """
    
    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The lid and box are initially seen as one 'block' (assembly).
        assembly = knob.on
        if assembly is None:
            assembly = sc.find('block')
        
        if assembly is None:
            return s.fail('perception')
            
        # Pedestal is the other block in the scene.
        pedestal = sc.find('block', exclude=[assembly])
        if pedestal is None or pedestal == assembly:
            return s.fail('perception')
        
        s.note(assembly_id=assembly.id, pedestal_id=pedestal.id, knob_id=knob.id)

    # 2. Open the Lid
    with step(r, 'open_lid') as s:
        # The lid slides out over the end where the knob is located.
        # Use the vector from assembly center to knob center as the direction.
        vec = np.array(knob.center) - np.array(assembly.center)
        direction = vec / np.linalg.norm(vec)
        
        # The lid slides out about 8 cm. 0.09m is sufficient to cover the range.
        path_open = along_track(knob, direction, 0.09)
        res_open, why = move_along(r, path_open)
        
        if res_open is None:
            # 'stuck' might mean it's already open or at the stop.
            if why == 'stuck':
                s.note(already_open=True)
            else:
                return s.fail(why)
        else:
            s.note(moved_mm=1000 * res_open.moved)

    # 3. Extract the Block
    with step(r, 'get_block') as s:
        # Fresh look to find the hidden block.
        sc_now = see(r)
        
        # Update references from the new look.
        box_now = sc_now.get(assembly)
        pedestal_now = sc_now.get(pedestal)
        
        if box_now is None or pedestal_now is None:
            # If IDs changed or parts disappeared, try finding by kind.
            box_now = sc_now.find('block', near=assembly.center)
            pedestal_now = sc_now.find('block', exclude=[box_now])
            if box_now is None or pedestal_now is None:
                return s.fail('perception')
            
        # The target block is small (~2cm) and stands inside the box.
        # It should be the smallest block near the box center.
        block = sc_now.find('block', near=box_now.center, exclude=[pedestal_now])
        if block is None:
            return s.fail('perception')
            
        # Target: place on top of the pedestal.
        dest = place_on(pedestal_now, block)
        # Look=True allows the robot to center the hanging block over the destination.
        dest.look = True 
        
        # Grasp at the top (at='top') to ensure the hand is high enough to clear the box walls.
        held, why = pick_for(r, block, dest, at='top')
        if held is None:
            return s.fail(why)
        
        # Put block on pedestal.
        why = put(r, held, dest)
        if why:
            return s.fail(why)
        
        s.note(block_id=block.id)

    # 4. Close the Lid
    with step(r, 'close_lid') as s:
        # Fresh look to locate the knob for the closing motion.
        sc_final = see(r)
        knob_f = sc_final.find('knob')
        if knob_f is None:
            return s.fail('perception')
            
        # Slide the lid back along the opposite direction of the opening move.
        # 0.1m distance to ensure it reaches the fully closed state.
        path_close = along_track(knob_f, -direction, 0.1)
        res_close, why_close = move_along(r, path_close)
        
        if res_close is None:
            if why_close != 'stuck':
                s.note(close_error=why_close)
            else:
                s.note(already_closed=True)
        else:
            s.note(moved_mm=1000 * res_close.moved)
        
        s.note(closed=True)

    return None

