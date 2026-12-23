from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the marker away in the drawer.
    1. Open the drawer by grasping the knob and pulling.
    2. Place the marker into the drawer tray across its width.
    3. Close the drawer by grasping the knob and pushing.
    """

    # Constants from task description
    TRAY_FLOOR = 0.010       # Tray floor is 1 cm above table
    KNOB_REACH = 0.020       # Knob sticks out ~2 cm
    PULL_DIST = 0.080        # Drawer run is 7.0-8.5 cm
    
    # --- Step 0: Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        # Cabinet is the largest block.
        cabinet = sc.find('block')
        if cabinet is None:
            return s.fail('perception')
        
        # Marker is another block (or potentially a board if thin).
        marker = sc.find('block', exclude=[cabinet])
        if marker is None:
            marker = sc.find('board')
        if marker is None:
            return s.fail('perception')
        
        # Cabinet geometry: slide axis is the direction from cabinet center towards the robot
        # Since the front faces the base, this vector is the pulling direction.
        C = np.array(cabinet.center)
        S = -C / np.linalg.norm(C)
        S_az = np.arctan2(S[1], S[0])
        
        # The cabinet's smallest dimension is its depth.
        depth = min(cabinet.length, cabinet.width)
        # Front panel center when closed
        front_xy_closed = C + S * (depth / 2)
        # Knob center when closed
        knob_xy_closed = front_xy_closed + S * KNOB_REACH
        knob_z = cabinet.top / 2
        
        s.note(cabinet_center=cabinet.center, slide_axis=S, knob_xy=knob_xy_closed)

    # --- Step 1: Open Drawer ---
    with step(r, 'open_drawer') as s:
        # Grasp perpendicular to slide axis
        grasp_R = topdown_R(S_az + np.pi/2)
        knob_pos_closed = np.array([knob_xy_closed[0], knob_xy_closed[1], knob_z])
        
        # Approach, grasp, and pull
        approach_pos = knob_pos_closed + S * 0.05
        r.move_line(approach_pos, grasp_R, T=1.5)
        r.open(0.04)
        r.move_line(knob_pos_closed, grasp_R, T=1.0)
        r.open(0.0) # Close gripper to grasp knob
        
        # Pull drawer out slowly to avoid dragging cabinet
        target_pull_pos = knob_pos_closed + S * PULL_DIST
        r.move_line(target_pull_pos, grasp_R, T=3.0)
        r.open(0.04)
        r.move_line(approach_pos, grasp_R, T=1.0)

    # --- Step 2: Put Marker in Drawer ---
    with step(r, 'place_marker') as s:
        # Update perceptions to see the tray inside the open drawer
        sc = see(r)
        
        marker_now = sc.find('block', exclude=[cabinet])
        if marker_now is None:
            marker_now = sc.find('board')
        if marker_now is None:
            return s.fail('perception')
            
        # The drawer's open part should be seen as a tray.
        tray = sc.find('tray')
        if tray:
            # Use the library helper to place the marker in the tray.
            # Marker must be placed across the drawer (perpendicular to S).
            dest = place_in(tray, marker_now, floor=TRAY_FLOOR, orient=('axis', S_az + np.pi/2))
        else:
            # Fallback: estimate tray center from the opened drawer position.
            tray_center_xy = front_xy_closed + S * (PULL_DIST * 0.5)
            dest = place_at(tray_center_xy, z=TRAY_FLOOR, orient=('axis', S_az + np.pi/2))
        
        held_marker, why = pick_for(r, marker_now, dest, at='mid')
        if held_marker is None:
            return s.fail(why)
            
        why_put = put(r, held_marker, dest)
        if why_put:
            return s.fail(why_put)

    # --- Step 3: Close Drawer ---
    with step(r, 'close_drawer') as s:
        # Find current knob position (drawer is open)
        knob_pos_open = knob_pos_closed + S * PULL_DIST
        
        approach_pos_open = knob_pos_open + S * 0.05
        grasp_R = topdown_R(S_az + np.pi/2)
        
        r.move_line(approach_pos_open, grasp_R, T=1.5)
        r.open(0.04)
        r.move_line(knob_pos_open, grasp_R, T=1.0)
        r.open(0.0)
        
        # Push the drawer back. Stop just before fully closed to prevent pushing the cabinet.
        target_push_pos = knob_pos_closed + S * 0.003
        r.move_line(target_push_pos, grasp_R, T=4.0)
        
        r.open(0.04)
        r.move_line(approach_pos_open, grasp_R, T=1.0)

    return None
