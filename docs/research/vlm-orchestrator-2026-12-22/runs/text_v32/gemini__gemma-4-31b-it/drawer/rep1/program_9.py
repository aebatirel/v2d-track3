from lib3 import *
import numpy as np

def run(r, sk):
    """
    Task: Put the marker away in the drawer.
    1. Perception: Identify the cabinet and the marker.
    2. Open Drawer: Grasp the knob and pull the drawer open.
    3. Place Marker: Pick the marker and place it width-wise in the drawer.
    4. Close Drawer: Grasp the knob and push the drawer closed.
    """

    # --- 1. Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # The cabinet and marker are usually seen as 'block'.
        # Cabinet is the largest; marker is the other.
        blocks = sc.all('block')
        # If marker is very thin, it might be seen as a 'board'.
        boards = sc.all('board')
        all_objs = blocks + boards
        
        if len(all_objs) < 2:
            return s.fail('perception')
            
        # Sort by area (length * width) to distinguish cabinet from marker.
        all_objs.sort(key=lambda b: (b.length * b.width) if (b.length and b.width) else 0, reverse=True)
        cabinet = all_objs[0]
        marker = all_objs[1]

        # Determine the pull direction (the direction the drawer slides out).
        # The drawer slides perpendicular to the cabinet's long axis (cabinet.axis).
        # The front faces the robot base, so the pull direction is roughly -cabinet.center.
        # cabinet.normal is a unit vector perpendicular to cabinet.axis.
        pull_dir = cabinet.normal
        if np.dot(pull_dir, -cabinet.center) < 0:
            pull_dir = -pull_dir
        
        # The knob is in the middle of the front panel.
        # cabinet.center is the middle of the cabinet volume.
        # The front panel is half the cabinet's width (the 'depth' dimension) from the center.
        # In the lib3 'block' definition, width is the shorter dimension.
        depth = cabinet.width
        knob_xy = cabinet.center + pull_dir * (depth / 2.0)
        knob_z = cabinet.top / 2.0
        
        # Target 3D positions for the knob.
        p_closed_3d = np.array([knob_xy[0], knob_xy[1], knob_z])
        # Drawer runs 7-8.5 cm. We pull it to 8 cm.
        p_open_3d = p_closed_3d + pull_dir * 0.08
        
        s.note(pull_dir=pull_dir, knob_xy=knob_xy, cabinet_az=cabinet.az)

    # --- 2. Open the Drawer ---
    with step(r, 'open_drawer') as s:
        # Plan grasp for the knob at the closed position, ensuring it is reachable at the open position.
        # We use a width slightly larger than the knob (12-15mm).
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
            
        # Move slowly to avoid dragging the cabinet.
        tcp_p, tcp_R = held_knob.tcp_for(p_open_3d, 0)
        r.move_line(tcp_p, tcp_R, 4.0)
        let_go(r, held_knob)

    # --- 3. Put Marker Away ---
    with step(r, 'put_marker') as s:
        # Refresh scene to find marker's updated position.
        sc = see(r)
        all_objs = sc.all('block') + sc.all('board')
        if len(all_objs) < 1:
            return s.fail('perception')
        
        # Find the marker again (the smaller object).
        all_objs.sort(key=lambda b: (b.length * b.width) if (b.length and b.width) else 0, reverse=True)
        marker = all_objs[1] if len(all_objs) > 1 else all_objs[0]
        
        # The marker must be placed width-wise (across the drawer).
        # The tray center is behind the open knob position.
        # Drawer inside is 8.7-10.7 cm long; the open part is ~8 cm.
        # We place it roughly 4 cm behind the open knob.
        tray_center_xy = p_open_3d[:2] - pull_dir * 0.04
        
        # Tray floor is 1 cm above table. Reference point (underside) at z=0.01.
        # Orient the marker along the cabinet's long axis (cabinet.az).
        dest_marker = place_at(
            tray_center_xy, 
            z=0.01, 
            orient=('axis', float(cabinet.az))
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
        
        # Push the drawer back slowly to the closed position.
        tcp_p, tcp_R = held_knob.tcp_for(p_closed_3d, 0)
        r.move_line(tcp_p, tcp_R, 4.0)
        let_go(r, held_knob)

    return None
