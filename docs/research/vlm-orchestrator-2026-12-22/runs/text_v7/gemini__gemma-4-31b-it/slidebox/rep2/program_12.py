from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on a pedestal,
    and close the lid.
    
    The core challenge is correctly identifying the box, lid, and pedestal
    at the start, as the lid and box are often perceived as a single 'block'
    before the lid is opened.
    """
    
    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')
        
        # The lid and box are initially seen as one unit ('assembly').
        # The knob's 'on' attribute points to this assembly.
        assembly = knob.on
        if assembly is None:
            # Fallback: the largest block is almost certainly the box.
            assembly = sc.find('block')
        
        if assembly is None:
            return s.fail('perception')
            
        # The pedestal is the other block (the smaller one).
        # We exclude the assembly to avoid picking the box as the pedestal.
        pedestal = sc.find('block', exclude=[assembly])
        if pedestal is None:
            # In some cases, if the assembly is perceived as a tray, 
            # the pedestal might be the only block.
            pedestal = sc.find('block')
        
        if pedestal is None or pedestal == assembly:
            return s.fail('perception')
        
        s.note(assembly_id=assembly.id, pedestal_id=pedestal.id, knob_id=knob.id)

    # 2. Open the Lid
    with step(r, 'open_lid') as s:
        # Determine the slide direction. The lid slides along the box's long axis.
        # The knob is located near the end that slides out.
        if hasattr(assembly, 'box') and assembly.box is not None:
            u = assembly.box.u
        else:
            # Fallback: direction from assembly center to knob center.
            vec = np.array(knob.center) - np.array(assembly.center)
            u = vec / np.linalg.norm(vec)
            
        # The direction to open is from the box center towards the knob.
        # We verify the orientation of u relative to the knob.
        direction = u if (np.array(knob.center) - np.array(assembly.center)) @ u > 0 else -u
        
        # The lid slides out about 8 cm. 0.09m is sufficient to hit the end stop.
        # We use move_along with along_track for the knob.
        path_open = along_track(knob, direction, 0.09, feature=None)
        res_open, why = move_along(r, path_open)
        
        if res_open is None:
            # If it's already open, move_along might return 'stuck'.
            if why == 'stuck':
                s.note(already_open=True)
            else:
                return s.fail(why)
        else:
            s.note(moved_mm=1000 * res_open.moved)

    # 3. Extract the Block
    with step(r, 'get_block') as s:
        # Look again now that the lid is open.
        sc_open = see(r)
        
        # Update references from the new look.
        assembly_now = sc_open.get(assembly.id)
        pedestal_now = sc_open.get(pedestal.id)
        
        # If the assembly split into box and lid, find the box (the larger one).
        if assembly_now is None:
            all_blocks = sc_open.all('block')
            # The box is the largest block in the scene now.
            assembly_now = max(all_blocks, key=lambda p: p.length) if all_blocks else None

        if assembly_now is None:
            return s.fail('perception')
        
        # The target block is a small block (~2cm) located inside the box.
        # It should be the block nearest the box's center.
        block = sc_open.find('block', near=assembly_now.center, exclude=[pedestal_now])
        if block is None:
            return s.fail('perception')
            
        # Goal: Place the block on the pedestal.
        if pedestal_now is None:
            # Fallback: find the pedestal block by size/position.
            pedestal_now = sc_open.find('block', exclude=[block, assembly_now])
            if pedestal_now is None:
                return s.fail('perception')

        dest = place_on(pedestal_now, block)
        
        # Use at='top' to grasp the block by its top face, clearing the box walls.
        held, why = pick_for(r, block, dest, at='top')
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)
        
        s.note(block_id=block.id)

    # 4. Close the Lid
    with step(r, 'close_lid') as s:
        # Use the return path provided by move_along to close the lid precisely.
        if res_open is not None:
            res_close, why_close = move_along(r, res_open.back)
            if res_close is None:
                if why_close != 'stuck':
                    s.note(close_error=why_close)
        else:
            # Fallback: manually plan the close motion if the open motion was skipped.
            sc_final = see(r)
            knob_f = sc_final.find('knob')
            box_f = sc_final.find('block') # Box is usually the largest block
            if knob_f and box_f:
                if hasattr(box_f, 'box') and box_f.box is not None:
                    u = box_f.box.u
                else:
                    u = (np.array(knob_f.center) - np.array(box_f.center))
                    u = u / np.linalg.norm(u)
                
                # Slide opposite to the direction from center to knob.
                dir_close = -u if (np.array(knob_f.center) - np.array(box_f.center)) @ u > 0 else u
                move_along(r, along_track(knob_f, dir_close, 0.1, feature=None))
        
        s.note(closed=True)

    return None
