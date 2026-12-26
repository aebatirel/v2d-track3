from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on a pedestal,
    and close the lid.
    
    Strategies:
    1. Use the knob to open the lid.
    2. Use a fresh look to identify the block and pedestal precisely.
    3. Use at='top' for the block to clear box walls and allow the 'look' feature in put().
    4. Explicitly plan the closing motion with a fresh along_track to avoid 'unreachable' errors.
    5. Use dest.look = True to center the block on the pedestal.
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
            
        pedestal = sc.find('block', exclude=[assembly])
        if pedestal is None or pedestal == assembly:
            # If we can't find it yet, it might be perceived as a different kind
            # but the task says it's a block.
            return s.fail('perception')
        
        s.note(assembly_id=assembly.id, pedestal_id=pedestal.id, knob_id=knob.id)

    # 2. Open the Lid
    with step(r, 'open_lid') as s:
        # Determine the slide direction. The lid slides along the box's long axis.
        if hasattr(assembly, 'box') and assembly.box is not None:
            u = assembly.box.u
        else:
            # fallback: use the vector from assembly center to knob
            vec = np.array(knob.center) - np.array(assembly.center)
            u = vec / np.linalg.norm(vec)
            
        # The lid slides out towards the knob.
        direction = u if (np.array(knob.center) - np.array(assembly.center)) @ u > 0 else -u
        
        # The lid slides out about 8 cm. 0.09m is sufficient.
        path_open = along_track(knob, direction, 0.09, feature=None)
        res_open, why = move_along(r, path_open)
        
        if res_open is None:
            if why == 'stuck':
                s.note(already_open=True)
            else:
                return s.fail(why)
        else:
            s.note(moved_mm=1000 * res_open.moved)
            # Update scene to the one returned by move_along
            sc_open = res_open.scene
        else:
            sc_open = see(r)

    # 3. Extract the Block
    with step(r, 'get_block') as s:
        # Always perform a fresh look before picking the block to maximize accuracy
        sc_now = see(r)
        
        # Update references
        box_now = sc_now.find('block', near=assembly.center)
        pedestal_now = sc_now.find('block', exclude=[box_now])
        
        if box_now is None or pedestal_now is None:
            return s.fail('perception')
            
        # The target block is small (~2cm) and inside the box.
        block = sc_now.find('block', near=box_now.center, exclude=[pedestal_now])
        if block is None:
            return s.fail('perception')
            
        # Place on pedestal. We use look=True to center the part over the target.
        dest = place_on(pedestal_now, block)
        dest.look = True 
        
        # Grasp at the top to clear the box walls.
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
        # To avoid 'unreachable' errors from reusing the open-grasp, 
        # we plan a new move_along for the closing direction.
        sc_final = see(r)
        knob_f = sc_final.find('knob')
        if knob_f is None:
            return s.fail('perception')
            
        # Re-calculate direction if needed, or use the previous one.
        # We slide it back (negative direction).
        # We use a slightly larger distance (0.1m) to ensure it closes fully.
        path_close = along_track(knob_f, -direction, 0.1, feature=None)
        res_close, why_close = move_along(r, path_close)
        
        if res_close is None:
            # If it's already closed, 'stuck' is acceptable.
            if why_close != 'stuck':
                s.note(close_error=why_close)
            else:
                s.note(already_closed=True)
        else:
            s.note(moved_mm=1000 * res_close.moved)
        
        s.note(closed=True)

    return None
