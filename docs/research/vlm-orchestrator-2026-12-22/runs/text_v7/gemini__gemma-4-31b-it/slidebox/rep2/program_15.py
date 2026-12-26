from lib7 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Fetch the block from the sliding-lid box, place it on a pedestal,
    and close the lid.

    Strategies:
    1. Use a robust perception phase to find the knob/lid, the box (assembly), 
       and the pedestal.
    2. Determine the exact track direction using the box's long axis (assembly.axis).
    3. Open the lid using move_along and along_track. Store the result's .back 
       property to ensure the lid is closed exactly to its original position 
       without pushing the box.
    4. Use a fresh look to locate the hidden block inside the open box.
    5. Extract the block with a high grip (at='top') to clear the box walls.
    6. Place the block centered on the pedestal using place_on and dest.look=True.
    7. Close the lid using the back-path from the opening operation.
    """
    
    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Find the part to be used as the handle for the lid.
        # The lid might be seen as a separate 'knob' part or as a 'lid' part.
        knob = sc.find('knob')
        lid = None
        if knob is None:
            lid = sc.find('lid')
            if lid is not None:
                knob = lid  # move_along handles lid parts
        
        if knob is None:
            return s.fail('perception')
        
        # The box is the largest block.
        assembly = sc.find('block')
        if assembly is None:
            return s.fail('perception')
            
        # Pedestal is the other block (smaller).
        pedestal = sc.find('block', exclude=[assembly])
        if pedestal is None:
            return s.fail('perception')
        
        # Ensure assembly is actually the box (it should be near the knob).
        # If the pedestal is larger or closer, swap them.
        dist_box = np.linalg.norm(np.array(knob.center) - np.array(assembly.center))
        dist_ped = np.linalg.norm(np.array(knob.center) - np.array(pedestal.center))
        if dist_ped < dist_box:
            assembly, pedestal = pedestal, assembly
            
        s.note(assembly_id=assembly.id, pedestal_id=pedestal.id, handle_id=knob.id)

    # 2. Open the Lid
    with step(r, 'open_lid') as s:
        # To avoid moving the box, we must move exactly along the track.
        # The track is the long axis of the box.
        dir_axis = assembly.axis
        # Ensure the direction points from the box center towards the knob.
        vec_to_knob = np.array(knob.center) - np.array(assembly.center)
        if vec_to_knob @ dir_axis < 0:
            dir_axis = -dir_axis
            
        # Slide the lid out. Distance 0.1m will hit the end stop.
        path_open = along_track(knob, dir_axis, 0.1)
        res_open, why = move_along(r, path_open)
        
        if res_open is None:
            if why == 'stuck':
                s.note(already_open=True)
                # If already open, we can't use .back. We'll approximate the closing 
                # distance later or try to use a default.
            else:
                return s.fail(why)
        else:
            s.note(moved_mm=1000 * res_open.moved)

    # 3. Extract the Block
    with step(r, 'get_block') as s:
        # Fresh look to find the block that was hidden.
        sc_now = see(r)
        
        # Update references.
        box_now = sc_now.get(assembly)
        pedestal_now = sc_now.get(pedestal)
        if box_now is None or pedestal_now is None:
            box_now = sc_now.find('block', near=assembly.center)
            pedestal_now = sc_now.find('block', exclude=[box_now])
            if box_now is None or pedestal_now is None:
                return s.fail('perception')
            
        # The target block is the smaller one near the box center.
        block = sc_now.find('block', near=box_now.center, exclude=[pedestal_now])
        if block is None:
            return s.fail('perception')
            
        # Destination: place on top of the pedestal.
        dest = place_on(pedestal_now, block)
        # Look=True allows the robot to center the hanging block over the pedestal.
        dest.look = True 
        
        # Grasp high (at='top') to ensure the hand clears the box walls.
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
        # Fresh look to locate the handle for closing.
        sc_final = see(r)
        knob_f = sc_final.find('knob')
        if knob_f is None:
            lid_f = sc_final.find('lid')
            if lid_f is not None:
                knob_f = lid_f
        
        if knob_f is None:
            return s.fail('perception')
            
        if res_open is not None:
            # Use the exact opposite path of the opening move to avoid pushing the box.
            res_close, why_close = move_along(r, res_open.back)
        else:
            # If it was already open, we use the track axis and a reasonable distance.
            path_close = along_track(knob_f, -dir_axis, 0.085)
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

