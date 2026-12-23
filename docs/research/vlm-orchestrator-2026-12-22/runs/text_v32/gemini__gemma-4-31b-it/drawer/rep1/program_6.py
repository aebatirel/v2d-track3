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
        
        # Cabinet is the largest block.
        cabinet = sc.find('block')
        if cabinet is None:
            return s.fail('perception')
        
        # Marker is another block or board.
        marker = sc.find('block', exclude=(cabinet,))
        if marker is None:
            marker = sc.find('board', exclude=(cabinet,))
        
        if marker is None:
            return s.fail('perception')
        
        # Determine the pull direction (from the cabinet's perspective, the front faces the arm's base).
        # The cabinet.normal is the unit vector across the long side (width), which is the depth axis.
        n = cabinet.normal
        # The pull direction is the one that points towards the arm's base.
        pull_unit_xy = n if np.dot(n, -cabinet.center) > 0 else -n
        
        # The drawer's front panel center is roughly half the depth from the cabinet's center.
        # Depth is roughly 11cm.
        front_center_xy = cabinet.center + pull_unit_xy * 0.055
        
        # The knob is at mid-height.
        knob_z = cabinet.top / 2
        
        # Positions for the knob (closed and open).
        # We assume the drawer is closed or nearly closed.
        p_closed_3d = np.array([front_center_xy[0], front_center_xy[1], knob_z])
        # Drawer runs 7.0-8.5 cm. We pull to 8 cm.
        pull_unit_3d = np.array([pull_unit_xy[0], pull_unit_xy[1], 0])
        p_open_3d = p_closed_3d + pull_unit_3d * 0.08
        
        s.note(front_center=front_center_xy, pull_dir=pull_unit_xy)

    # --- 2. Open the Drawer ---
    with step(r, 'open_drawer') as s:
        # Use plan_grasp for the knob.
        # The knob is 12-15mm across; width=0.03 allows for a safe grip.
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
        # Important: held.tcp_for returns (point, orientation).
        tcp_p, tcp_R = held_knob.tcp_for(p_open_3d, 0)
        r.move_line(tcp_p, tcp_R, 3.0)
        r.let_go(held_knob)

    # --- 3. Put Marker Away ---
    with step(r, 'put_marker') as s:
        # Re-see to find the drawer tray.
        sc = see(r)
        tray = sc.find('tray')
        
        if tray is not None:
            # Use the library's place_in for trays.
            dest_marker = place_in(
                tray, 
                marker, 
                floor=0.01, 
                orient=('axis', across(tray))
            )
        else:
            # Fallback: manual Place in the opened drawer space.
            # The tray center is roughly 5cm behind the open knob position.
            drawer_center_xy = p_open_3d[:2] - pull_unit_xy * 0.05
            # Orient the marker width-wise (along the cabinet's long axis).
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
        r.let_go(held_knob)

    return None

