from lib3 import *
import numpy as np
import math

def run(r, sk):
    """
    Task: Put the marker away in the drawer.
    1. Perception: Find the cabinet, the marker, and the drawer knob.
    2. Open the drawer: Grasp the knob and pull it outwards.
    3. Place the marker: Pick up the marker and place it width-wise in the drawer.
    4. Close the drawer: Grasp the knob and push it back to its original position.
    """
    
    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # The cabinet is the largest block. The marker is a smaller block.
        # The knob might be seen as a 'lid' (knob + plate) or a small 'block'.
        knob_lid = sc.find('lid')
        blocks = sc.all('block')
        # Sort blocks by radius descending (Cabinet, Marker, maybe Knob)
        sorted_blocks = sorted(blocks, key=lambda x: x.radius, reverse=True)
        
        if not sorted_blocks:
            return s.fail('perception')
            
        cabinet = sorted_blocks[0]
        
        # Determine marker and knob parts
        if knob_lid:
            # Knob is found as a lid; the next largest block should be the marker
            knob_part = knob_lid
            marker = sorted_blocks[1] if len(sorted_blocks) >= 2 else None
        else:
            # Knob not a lid; check if it's the smallest of three blocks
            if len(sorted_blocks) >= 3:
                marker = sorted_blocks[1]
                knob_part = sorted_blocks[2]
            elif len(sorted_blocks) == 2:
                # Only cabinet and marker seen; knob perception failed
                return s.fail('perception')
            else:
                return s.fail('perception')
        
        if marker is None or knob_part is None:
            return s.fail('perception')
        
        # Store original position to ensure the drawer is closed properly
        original_knob_center = knob_part.center

    # 2. Open the Drawer
    with step(r, 'open_drawer') as s:
        # Determine the pull direction.
        # If the knob is a lid, across(knob) is perpendicular to the front panel.
        # Otherwise, use the cabinet's axis (long side = front panel).
        if knob_lid:
            pull_az = across(knob_lid)
        else:
            pull_az = across(cabinet)
            
        pull_vec = np.array([math.cos(pull_az), math.sin(pull_az)])
        # Ensure pull vector points generally towards the robot base
        if np.dot(pull_vec, -original_knob_center) < 0:
            pull_vec = -pull_vec
        
        # Grasp the knob (using a simple place_at to guide the grasp)
        held_knob, why = pick_for(r, knob_part, place_at(original_knob_center))
        if held_knob is None:
            return s.fail(why)
        
        # Pull the drawer out (~8cm, as the run is 7-8.5cm)
        target_pos = original_knob_center + pull_vec * 0.08
        # Use a slow move to avoid dragging the cabinet
        r.move_line(held_knob.tcp_for(target_pos, 0), held_knob.plan.R, 3.0)
        r.let_go(held_knob)

    # 3. Put Marker Away
    with step(r, 'put_marker') as s:
        # Look again to locate the now-open drawer as a tray
        sc = see(r)
        tray = sc.find('tray')
        if tray is None:
            # Fallback: if not a tray, try to find a block near the open drawer
            return s.fail('perception')
        
        # Place marker in the drawer width-wise (across the tray axis)
        # floor=0.01 because the drawer floor is 1cm above the table.
        dest_marker = place_in(tray, marker, floor=0.01, orient=('axis', across(tray)))
        
        held_marker, why = pick_for(r, marker, dest_marker)
        if held_marker is None:
            return s.fail(why)
        
        why = put(r, held_marker, dest_marker)
        if why:
            return s.fail(why)

    # 4. Close the Drawer
    with step(r, 'close_drawer') as s:
        # Re-identify the knob in the current scene
        sc = see(r)
        knob_now = sc.find('lid')
        if knob_now is None:
            blocks = sc.all('block')
            sorted_blocks = sorted(blocks, key=lambda x: x.radius)
            knob_now = sorted_blocks[0] if sorted_blocks else None
            
        if knob_now is None:
            return s.fail('perception')
            
        # Grasp the knob to push it back
        held_knob, why = pick_for(r, knob_now, place_at(knob_now.center))
        if held_knob is None:
            return s.fail(why)
        
        # Push back to the original start position to ensure it is fully closed
        r.move_line(held_knob.tcp_for(original_knob_center, 0), held_knob.plan.R, 3.0)
        r.let_go(held_knob)

    return None

