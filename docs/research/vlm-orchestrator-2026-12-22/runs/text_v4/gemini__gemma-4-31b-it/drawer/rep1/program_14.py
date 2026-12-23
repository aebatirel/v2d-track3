from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the marker away in the drawer.
    1. Open the drawer by grasping the knob and pulling.
    2. Place the marker into the drawer tray across its width.
    3. Close the drawer by grasping the knob and pushing.
    """

    # Constants based on task description
    TRAY_FLOOR = 0.012       # Tray floor is 1 cm above table
    KNOB_REACH = 0.020       # Knob sticks out ~2 cm
    PULL_DIST = 0.078        # Target drawer run (between 7.0 and 8.5 cm)
    CABINET_DEPTH = 0.11     # Approximate depth 10-12 cm
    
    # --- Step 0: Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        # Cabinet is the largest block.
        cabinet = sc.find('block')
        if cabinet is None:
            return s.fail('perception')
        
        # Marker is another block (or board).
        marker = sc.find('block', exclude=[cabinet])
        if marker is None:
            marker = sc.find('board')
        if marker is None:
            return s.fail('perception')
        
        # Cabinet geometry: 
        # Slide axis S is the direction from cabinet center towards the arm base.
        C = np.array(cabinet.center)
        S = -C / np.linalg.norm(C)
        S_az = np.arctan2(S[1], S[0])
        S_3d = np.array([S[0], S[1], 0.0])
        
        # Front panel center when closed: C + S * (depth/2)
        # depth is the dimension along S.
        depth = min(cabinet.length, cabinet.width)
        front_xy = C + S * (depth / 2)
        
        # Knob center when closed: shifted by KNOB_REACH
        knob_xy_closed = front_xy + S * KNOB_REACH
        knob_z = cabinet.top / 2
        knob_pos_closed = np.array([knob_xy_closed[0], knob_xy_closed[1], knob_z])
        
        s.note(cabinet_center=cabinet.center, slide_axis=S, knob_xy=knob_xy_closed)

    # --- Step 1: Open Drawer ---
    with step(r, 'open_drawer') as s:
        # Grasp the knob from the sides (perpendicular to pull axis S)
        grasp_az = S_az + np.pi/2
        grasp_R = topdown_R(grasp_az)
        
        # Approach from the front to avoid colliding with the cabinet
        approach_pos = knob_pos_closed + S_3d * 0.05
        r.move_line(approach_pos, grasp_R, T=1.5)
        r.open(0.04)
        r.move_line(knob_pos_closed, grasp_R, T=1.0)
        r.open(0.0) # Close gripper to grasp knob
        
        # Pull drawer out slowly to avoid dragging the cabinet
        target_pull_pos = knob_pos_closed + S_3d * PULL_DIST
        r.move_line(target_pull_pos, grasp_R, T=3.0)
        r.open(0.04)
        # Retreat to a safe position
        r.move_line(approach_pos, grasp_R, T=1.0)

    # --- Step 2: Put Marker in Drawer ---
    with step(r, 'place_marker') as s:
        # Look again to find the marker and the open drawer
        sc = see(r)
        
        marker_now = sc.find('block', exclude=[cabinet])
        if marker_now is None:
            marker_now = sc.find('board')
        if marker_now is None:
            return s.fail('perception')
            
        # The drawer is often detected as a 'cup' or 'tray'.
        # We avoid place_in(cup, ...) as it often leads to unreachable 'too_wide' errors
        # because it tries to go inside the rim. Instead, we use place_at.
        # Target xy: a bit behind the front panel of the open drawer.
        # The front panel is at front_xy + S * PULL_DIST.
        tray_target_xy = (front_xy + S * PULL_DIST) - S * 0.05
        
        # Marker must be placed across the drawer (perpendicular to pull axis S)
        dest = place_at(tray_target_xy, z=TRAY_FLOOR, 
                        orient=('axis', S_az + np.pi/2), 
                        hover=0.10, descent_speed=0.02)
        
        # Grasp the cylinder's diameter (mid-height).
        held_marker, why = pick_for(r, marker_now, dest, at='mid')
        if held_marker is None:
            return s.fail(why)
            
        why_put = put(r, held_marker, dest)
        if why_put:
            return s.fail(why_put)

    # --- Step 3: Close Drawer ---
    with step(r, 'close_drawer') as s:
        # Estimated knob position when drawer is open
        knob_pos_open = knob_pos_closed + S_3d * PULL_DIST
        
        # Approach from the front
        approach_pos_open = knob_pos_open + S_3d * 0.05
        grasp_az = S_az + np.pi/2
        grasp_R = topdown_R(grasp_az)
        
        r.move_line(approach_pos_open, grasp_R, T=1.5)
        r.open(0.04)
        r.move_line(knob_pos_open, grasp_R, T=1.0)
        r.open(0.0)
        
        # Push the drawer back slowly. 
        # Stop just before fully closed to ensure the cabinet isn't dragged.
        target_push_pos = knob_pos_closed + S_3d * 0.003
        r.move_line(target_push_pos, grasp_R, T=4.0)
        
        r.open(0.04)
        # Move away to clear the cabinet
        r.move_line(approach_pos_open, grasp_R, T=1.0)

    return None

