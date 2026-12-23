from lib3 import *
import numpy as np

def run(r, sk):
    """
    Task: Put the marker away in the drawer.
    1. Perception: Identify the cabinet and the marker.
    2. Open Drawer: Grasp the knob and pull the drawer open slowly.
    3. Place Marker: Pick the marker and place it width-wise in the drawer.
    4. Close Drawer: Grasp the knob and push the drawer closed slowly.
    """

    # --- 1. Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The cabinet and marker are blocks. The cabinet is the larger one.
        blocks = sc.all('block')
        # If not enough blocks, check for boards (marker might be thin)
        boards = sc.all('board')
        all_objs = blocks + boards
        
        if len(all_objs) < 2:
            return s.fail('perception')
            
        # Cabinet is the largest object
        all_objs.sort(key=lambda b: b.length * b.width if b.length and b.width else 0, reverse=True)
        cabinet = all_objs[0]
        marker = all_objs[1]

        # Pull direction: from cabinet center towards the robot base (origin)
        # The cabinet is roughly 20cm away, so -center is a good direction.
        pull_dir_xy = -cabinet.center / np.linalg.norm(cabinet.center)
        
        # Cabinet depth is 10-12 cm. Front panel center is depth/2 from center.
        # We use 0.055m as an estimate for depth/2.
        front_center_xy = cabinet.center + pull_dir_xy * 0.055
        knob_z = cabinet.top / 2
        
        # Target positions for the knob (3D)
        p_closed_3d = np.array([front_center_xy[0], front_center_xy[1], knob_z])
        # Drawer run is 7.0-8.5 cm. We pull it to 8 cm.
        p_open_3d = p_closed_3d + np.array([pull_dir_xy[0], pull_dir_xy[1], 0]) * 0.08
        
        s.note(front_center=front_center_xy, pull_dir=pull_dir_xy)

    # --- 2. Open the Drawer ---
    with step(r, 'open_drawer') as s:
        # Use a slightly higher z for the grab approach to avoid pushing the cabinet.
        # We plan the grasp for the closed position and ensure it works for the open one.
        grasp_open = plan_grasp(
            r, 
            p_closed_3d, 
            width=0.03, 
            top=knob_z + 0.01, 
            z=knob_z, 
            later=[p_open_3d]
        )
        
        held_knob = grab(r, grasp_open)
        if held_knob is None:
            # CRITICAL: If we didn't actually grab the knob, DO NOT move.
            return s.fail('grasp_miss')
            
        # Move slowly to avoid dragging the cabinet if the grip is loose.
        tcp_p, tcp_R = held_knob.tcp_for(p_open_3d, 0)
        r.move_line(tcp_p, tcp_R, 4.0)
        let_go(r, held_knob)

    # --- 3. Put Marker Away ---
    with step(r, 'put_marker') as s:
        # Re-see to get the marker's current position and confirm the cabinet's state.
        sc = see(r)
        
        # Re-identify the marker.
        all_objs = sc.all('block') + sc.all('board')
        if len(all_objs) < 1:
            return s.fail('perception')
        
        # The cabinet is still the largest. The marker is the other.
        all_objs.sort(key=lambda b: b.length * b.width if b.length and b.width else 0, reverse=True)
        marker = all_objs[1] if len(all_objs) > 1 else all_objs[0]
        
        # The marker must be placed width-wise (across the drawer).
        # The drawer's width is the cabinet's width (axis of the cabinet).
        # Tray center is roughly 5cm behind the open knob position.
        tray_center_xy = p_open_3d[:2] - pull_dir_xy * 0.05
        
        # Floor is 1cm above table.
        dest_marker = place_at(
            tray_center_xy, 
            z=0.01, 
            orient=('axis', cabinet.axis)
        )
        
        # Pick and place the marker.
        held_marker, why = pick_for(r, marker, dest_marker)
        if held_marker is None:
            return s.fail(why)
        
        why = put(r, held_marker, dest_marker)
        if why:
            return s.fail(why)

    # --- 4. Close the Drawer ---
    with step(r, 'close_drawer') as s:
        # Grasp the knob at the open position.
        grasp_close = plan_grasp(
            r, 
            p_open_3d, 
            width=0.03, 
            top=knob_z + 0.01, 
            z=knob_z, 
            later=[p_closed_3d]
        )
        
        held_knob = grab(r, grasp_close)
        if held_knob is None:
            return s.fail('grasp_miss')
        
        # Push the drawer back slowly.
        tcp_p, tcp_R = held_knob.tcp_for(p_closed_3d, 0)
        r.move_line(tcp_p, tcp_R, 4.0)
        let_go(r, held_knob)

    return None

