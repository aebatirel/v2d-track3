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
    PULL_DIST = 0.080        # Drawer run is 7.0-8.5 cm
    TRAY_FLOOR = 0.010       # Tray floor is 1 cm above table
    KNOB_REACH = 0.020       # Knob sticks out ~2 cm
    
    # --- Step 0: Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        # Cabinet is the largest block.
        cabinet = sc.find('block')
        if cabinet is None:
            return s.fail('perception')
        
        # Marker is another block or potentially a board if seen as thin.
        marker = sc.find('block', exclude=[cabinet])
        if marker is None:
            marker = sc.find('board')
        if marker is None:
            return s.fail('perception')
        
        # Cabinet geometry
        cabinet_center_xy = np.array(cabinet.center)
        # Slide axis is the direction from cabinet center towards the robot
        slide_axis_xy = -cabinet_center_xy / np.linalg.norm(cabinet_center_xy)
        slide_az = np.arctan2(slide_axis_xy[1], slide_axis_xy[0])
        
        # Cabinet dimensions: smaller dimension is likely the depth
        depth = min(cabinet.length, cabinet.width)
        # Front panel center when closed
        front_xy_closed = cabinet_center_xy + slide_axis_xy * (depth / 2)
        # Knob center when closed
        knob_xy_closed = front_xy_closed + slide_axis_xy * KNOB_REACH
        knob_z = cabinet.top / 2
        
        # 3D vectors for movements
        S_3d = np.array([slide_axis_xy[0], slide_axis_xy[1], 0])
        knob_pos_closed_3d = np.array([knob_xy_closed[0], knob_xy_closed[1], knob_z])
        
        s.note(cabinet_center=cabinet.center, slide_axis=slide_axis_xy, knob_xy=knob_xy_closed)

    # --- Step 1: Open Drawer ---
    with step(r, 'open_drawer') as s:
        # Jaws should be perpendicular to the slide axis to grip the knob
        grasp_R = topdown_R(slide_az + np.pi/2)
        
        # Approach from the outside
        approach_pos = knob_pos_closed_3d + S_3d * 0.05
        
        r.move_line(approach_pos, grasp_R, T=2.0)
        r.open(0.04)
        r.move_line(knob_pos_closed_3d, grasp_R, T=1.0)
        r.close(0.015) # Close on the knob (12-15mm)
        
        # Pull drawer out
        target_pull_pos = knob_pos_closed_3d + S_3d * PULL_DIST
        r.move_line(target_pull_pos, grasp_R, T=3.0)
        r.open(0.04)
        r.move_line(approach_pos, grasp_R, T=1.0)

    # --- Step 2: Put Marker in Drawer ---
    with step(r, 'place_marker') as s:
        # Update perceptions to find the marker's current position
        sc = see(r)
        
        marker_now = sc.find('block', exclude=[cabinet])
        if marker_now is None:
            marker_now = sc.find('board')
        if marker_now is None:
            return s.fail('perception')
            
        # Tray center: Estimated based on the opened drawer (halfway between closed front and open end)
        tray_center_xy = front_xy_closed + slide_axis_xy * (PULL_DIST * 0.5)
        
        # Marker must be placed across the drawer (perpendicular to slide_axis)
        marker_az = slide_az + np.pi/2
        
        # Define the place
        dest = place_at(tray_center_xy, z=TRAY_FLOOR, orient=('axis', marker_az))
        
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
        knob_pos_open_3d = knob_pos_closed_3d + S_3d * PULL_DIST
        
        # Approach and grasp
        approach_pos_open = knob_pos_open_3d + S_3d * 0.05
        grasp_R = topdown_R(slide_az + np.pi/2)
        
        r.move_line(approach_pos_open, grasp_R, T=2.0)
        r.open(0.04)
        r.move_line(knob_pos_open_3d, grasp_R, T=1.0)
        r.close(0.015)
        
        # Push the drawer back. Stop slightly before fully closed to avoid dragging the cabinet
        target_push_pos = knob_pos_closed_3d + S_3d * 0.003
        # Move slowly to avoid cabinet shift
        r.move_line(target_push_pos, grasp_R, T=4.0)
        
        r.open(0.04)
        r.move_line(approach_pos_open, grasp_R, T=1.0)

    return None

