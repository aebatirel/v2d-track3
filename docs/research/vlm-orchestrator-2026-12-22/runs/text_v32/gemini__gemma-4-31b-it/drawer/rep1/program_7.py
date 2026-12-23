from lib3 import *
import numpy as np

def run(r, sk):
    """
    Task: Put the marker away in the drawer.
    1. Perception: Identify the cabinet and the marker.
    2. Open Drawer: Grasp the knob and pull the drawer open.
    3. Place Marker: Pick the marker and place it width-wise in the drawer tray.
    4. Close Drawer: Grasp the knob and push the drawer closed.
    """

    # --- 1. Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The cabinet and marker are both blocks. The cabinet is the larger one.
        blocks = sc.all('block')
        if len(blocks) < 2:
            # Fallback to check for board in case the marker is thin
            marker_alt = sc.find('board')
            if marker_alt is None:
                return s.fail('perception')
            # Use the largest block as the cabinet
            cabinet = blocks[0] if blocks else None
            marker = marker_alt
        else:
            # Sort by size (n points or length/width)
            blocks.sort(key=lambda b: b.length * b.width if b.length and b.width else 0, reverse=True)
            cabinet = blocks[0]
            marker = blocks[1]

        if cabinet is None or marker is None:
            return s.fail('perception')
        
        # The front of the cabinet faces the arm's base. 
        # The depth axis is cabinet.normal. The pull direction is the one pointing towards the base.
        n = cabinet.normal
        pull_unit_xy = n if np.dot(n, -cabinet.center) > 0 else -n
        
        # Cabinet depth is 10-12 cm. The front panel center is roughly depth/2 from center.
        # Average depth = 11 cm.
        front_center_xy = cabinet.center + pull_unit_xy * 0.055
        
        # The knob is at mid-height.
        knob_z = cabinet.top / 2
        
        # Positions for the knob.
        p_closed_3d = np.array([front_center_xy[0], front_center_xy[1], knob_z])
        # Drawer run is 7.0-8.5 cm. We pull it to 8 cm.
        pull_unit_3d = np.array([pull_unit_xy[0], pull_unit_xy[1], 0])
        p_open_3d = p_closed_3d + pull_unit_3d * 0.08
        
        s.note(front_center=front_center_xy, pull_dir=pull_unit_xy)

    # --- 2. Open the Drawer ---
    with step(r, 'open_drawer') as s:
        # The knob is 12-15mm across. Grab width 0.03 is safe.
        # We ensure the grasp is valid for both closed and open poses.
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
            return s.fail('grasp_miss')
            
        # Move to the open position.
        tcp_p, tcp_R = held_knob.tcp_for(p_open_3d, 0)
        r.move_line(tcp_p, tcp_R, 3.0)
        let_go(r, held_knob)

    # --- 3. Put Marker Away ---
    with step(r, 'put_marker') as s:
        # Re-see to identify the drawer as a tray and re-locate the marker.
        sc = see(r)
        tray = sc.find('tray')
        
        # Re-find the marker (it might have moved slightly or indices changed).
        blocks = sc.all('block')
        if len(blocks) >= 2:
            blocks.sort(key=lambda b: b.length * b.width if b.length and b.width else 0, reverse=True)
            marker = blocks[1]
        elif len(blocks) == 1:
            marker = blocks[0]
        else:
            marker = sc.find('board')
        
        if marker is None:
            return s.fail('perception')

        if tray is not None:
            # Use the library's place_in for trays.
            # floor=0.01 as specified in the task description (floor is 1cm above table).
            dest_marker = place_in(
                tray, 
                marker, 
                floor=0.01, 
                orient=('axis', across(tray))
            )
        else:
            # Fallback: manual Place if the tray isn't recognized.
            # Tray center is roughly 5cm behind the open knob position.
            drawer_center_xy = p_open_3d[:2] - pull_unit_xy * 0.05
            # Marker must be width-wise (along cabinet's width axis).
            cabinet_az = np.arctan2(cabinet.axis[1], cabinet.axis[0])
            dest_marker = place_at(
                drawer_center_xy, 
                z=0.01, 
                orient=('axis', cabinet_az)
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
        # Now the knob is at p_open_3d.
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
        
        # Push the drawer back to the closed position.
        tcp_p, tcp_R = held_knob.tcp_for(p_closed_3d, 0)
        r.move_line(tcp_p, tcp_R, 3.0)
        let_go(r, held_knob)

    return None
