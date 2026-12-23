from lib3 import *
import numpy as np
import math

def run(r, sk):
    """
    Task: Put the marker away in the drawer.
    1. Perception: Identify the cabinet, the drawer knob, and the marker.
    2. Open Drawer: Grasp the knob and pull the drawer open linearly to avoid shifting the cabinet.
    3. Place Marker: Pick the marker and place it width-wise in the open tray.
    4. Close Drawer: Grasp the knob again and push the drawer closed linearly.
    """

    # --- 1. Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        # The cabinet is the largest 'block'.
        cabinet = sc.find('block')
        if cabinet is None:
            return s.fail('perception')
        
        # The knob may be seen as a 'lid' (knob + front panel).
        knob_part = sc.find('lid')
        if knob_part:
            knob_xy = np.array(knob_part.knob['center'])
            knob_z = knob_part.knob['top']
        else:
            # Fallback: Use cabinet center and its normal (vector across the long side).
            # The front faces the robot.
            norm = np.array(cabinet.normal)
            # Ensure norm points towards the robot (roughly in direction of -cabinet.center).
            if np.dot(norm, -np.array(cabinet.center)) < 0:
                norm = -norm
            
            # Depth of the cabinet is its smaller dimension.
            depth = cabinet.width if (cabinet.width and cabinet.length and cabinet.width < cabinet.length) else 0.11
            knob_xy = np.array(cabinet.center) + norm * (depth / 2.0)
            knob_z = cabinet.top / 2.0
        
        # The marker can be a 'block' or a 'board'.
        marker = sc.find('block', exclude=[cabinet])
        if marker is None:
            marker = sc.find('board', exclude=[cabinet])
        if marker is None:
            return s.fail('perception')
        
        # Pull direction is the unit vector from cabinet center to the knob.
        pull_dir_2d = knob_xy - np.array(cabinet.center)
        pull_dir_2d /= np.linalg.norm(pull_dir_2d)
        
        # Drawer runs 7.0-8.5 cm.
        open_dist = 0.08
        p_closed_3d = np.array([knob_xy[0], knob_xy[1], knob_z])
        p_open_3d = p_closed_3d + np.array([pull_dir_2d[0], pull_dir_2d[1], 0]) * open_dist
        
        s.note(pull_dir=pull_dir_2d, knob_xy=knob_xy, open_dist=open_dist)

    # --- 2. Open the Drawer ---
    with step(r, 'open_drawer') as s:
        # Knob is 12-15mm. Use a grasp width slightly larger.
        # Grasp the knob around its middle height.
        grasp_open = plan_grasp(
            r, 
            knob_xy, 
            width=0.02, 
            top=knob_z + 0.005, 
            z=knob_z, 
            later=[p_open_3d]
        )
        
        held_knob = grab(r, grasp_open)
        # Check if the knob was actually grabbed.
        if held_knob is None:
            return s.fail('grasp_miss')
            
        # Move slowly and linearly along the drawer's axis.
        tcp_p, tcp_R = held_knob.tcp_for(p_open_3d, 0)
        r.move_line(tcp_p, tcp_R, T=4.0)
        let_go(r, held_knob)

    # --- 3. Put Marker Away ---
    with step(r, 'put_marker') as s:
        # Re-perceive to account for any shift.
        sc = see(r)
        marker = sc.find('block', exclude=[cabinet])
        if marker is None:
            marker = sc.find('board', exclude=[cabinet])
        if marker is None:
            return s.fail('perception')
        
        # Tray center: Drawer is open 8cm. Tray is ~10cm deep.
        # Place the marker width-wise in the tray.
        tray_center = knob_xy + pull_dir_2d * (open_dist * 0.6)
        
        # Marker must be placed perpendicular to the pull direction.
        marker_az = math.atan2(pull_dir_2d[0], -pull_dir_2d[1])
        
        dest_marker = place_at(
            tray_center, 
            z=0.01, # Tray floor is 1cm above table
            orient=('axis', marker_az)
        )
        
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
            knob_xy + pull_dir_2d * open_dist, 
            width=0.02, 
            top=knob_z + 0.005, 
            z=knob_z, 
            later=[p_closed_3d]
        )
        
        held_knob = grab(r, grasp_close)
        if held_knob is None:
            return s.fail('grasp_miss')
        
        # Push the drawer back linearly and slowly.
        tcp_p, tcp_R = held_knob.tcp_for(p_closed_3d, 0)
        r.move_line(tcp_p, tcp_R, T=4.0)
        let_go(r, held_knob)

    return None

