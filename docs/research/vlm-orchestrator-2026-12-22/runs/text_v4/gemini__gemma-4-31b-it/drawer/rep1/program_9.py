from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the marker away in the drawer.
    1. Open the drawer by grasping the knob and pulling.
    2. Place the marker into the drawer tray.
    3. Close the drawer by grasping the knob and pushing.
    """

    # Constants from task description
    KNOB_Z_OFFSET = 0.025    # Knob is at mid-height of cabinet (approx 0.025-0.028)
    PULL_DIST = 0.080        # Drawer run is 7-8.5 cm
    TRAY_FLOOR = 0.010       # Tray floor is 1 cm above table
    
    # --- Step 0: Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        # Cabinet is the largest block.
        cabinet = sc.find('block')
        if cabinet is None:
            return s.fail('perception')
        
        # Marker is another block or a board.
        marker = sc.find('block', exclude=[cabinet])
        if marker is None:
            marker = sc.find('board')
        if marker is None:
            return s.fail('perception')
        
        # Cabinet geometry
        cabinet_center = np.array(cabinet.center)
        # Slide axis is the direction the drawer moves (outwards, towards the robot)
        slide_axis = -cabinet_center / np.linalg.norm(cabinet_center)
        
        # Front panel of the cabinet is approximately at cabinet_center + slide_axis * (depth/2)
        depth = min(cabinet.length, cabinet.width)
        front_xy_closed = cabinet_center + slide_axis * (depth / 2)
        
        # Knob is in the middle of the front panel, sticking out slightly.
        knob_xy_closed = front_xy_closed + slide_axis * 0.02
        knob_z = cabinet.top / 2
        
        s.note(cabinet_center=cabinet.center, slide_axis=slide_axis, knob_xy=knob_xy_closed)

    # --- Step 1: Open Drawer ---
    with step(r, 'open_drawer') as s:
        # Manually grasp the knob to ensure reliability
        # Jaws should be perpendicular to the slide axis
        knob_pos = np.array([knob_xy_closed[0], knob_xy_closed[1], knob_z])
        slide_az = np.arctan2(slide_axis[1], slide_axis[0])
        grasp_R = topdown_R(slide_az + np.pi/2)
        
        # Approach from the outside
        approach_pos = knob_pos + slide_axis * 0.05
        
        r.move_line(approach_pos, grasp_R, T=2.0)
        r.open(0.04)
        r.move_line(knob_pos, grasp_R, T=1.0)
        r.close(0.015) # Close tighter on the knob (12-15mm)
        
        # Pull drawer out
        target_pull_pos = knob_pos + slide_axis * PULL_DIST
        r.move_line(target_pull_pos, grasp_R, T=3.0)
        r.open(0.04)
        r.move_line(approach_pos, grasp_R, T=1.0)

    # --- Step 2: Put Marker in Drawer ---
    with step(r, 'place_marker') as s:
        # Update perceptions
        sc = see(r)
        
        # Find the marker again
        marker_now = sc.find('block', exclude=[])
        if marker_now is not None and np.linalg.norm(np.array(marker_now.center) - cabinet_center) < 0.1:
            all_blocks = sc.all('block')
            marker_now = all_blocks[1] if len(all_blocks) > 1 else None
        if marker_now is None:
            marker_now = sc.find('board')
        if marker_now is None:
            return s.fail('perception')
            
        # Tray center: estimated based on the opened drawer
        # Tray is roughly half the pull distance from the closed front
        tray_center = front_xy_closed + slide_axis * (PULL_DIST * 0.5)
        
        # The marker must be placed across the drawer (perpendicular to slide_axis)
        marker_az = slide_az + np.pi/2
        
        # Define the place
        dest = place_at(tray_center, z=TRAY_FLOOR, orient=('axis', marker_az))
        
        # Pick and place the marker
        held_marker, why = pick_for(r, marker_now, dest, at='mid')
        if held_marker is None:
            return s.fail(why)
            
        why_put = put(r, held_marker, dest)
        if why_put:
            return s.fail(why_put)

    # --- Step 3: Close Drawer ---
    with step(r, 'close_drawer') as s:
        # Find the current knob position (drawer is open)
        knob_xy_open = knob_xy_closed + slide_axis * PULL_DIST
        knob_pos_open = np.array([knob_xy_open[0], knob_xy_open[1], knob_z])
        
        # Approach and grasp
        approach_pos_open = knob_pos_open + slide_axis * 0.05
        grasp_R = topdown_R(slide_az + np.pi/2)
        
        r.move_line(approach_pos_open, grasp_R, T=2.0)
        r.open(0.04)
        r.move_line(knob_pos_open, grasp_R, T=1.0)
        r.close(0.015)
        
        # Push the drawer back to just before the closed position to avoid dragging
        target_push_pos = knob_pos_open - slide_axis * (PULL_DIST - 0.003)
        # Move slowly to avoid cabinet shift
        r.move_line(target_push_pos, grasp_R, T=4.0)
        
        r.open(0.04)
        r.move_line(approach_pos_open, grasp_R, T=1.0)

    return None

