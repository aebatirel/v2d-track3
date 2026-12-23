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
        # Marker might be seen as 'board' if it's thin enough.
        all_objs = sc.all('block') + sc.all('board')
        
        if len(all_objs) < 2:
            return s.fail('perception')
            
        # Sort by area to distinguish cabinet (largest) from marker.
        all_objs.sort(key=lambda b: (b.length * b.width) if (b.length and b.width) else 0, reverse=True)
        cabinet = all_objs[0]
        marker = all_objs[1]

        # Determine the pull direction (the direction the drawer slides out).
        # The drawer slides along the cabinet's short axis (cabinet.normal).
        # The front faces the robot base, so the pull direction points towards the origin (0,0).
        pull_dir = cabinet.normal
        if np.dot(pull_dir, -cabinet.center) < 0:
            pull_dir = -pull_dir
        
        # The knob is in the middle of the front panel.
        # The distance from the cabinet center to the front panel is half the cabinet's depth.
        # For the cabinet, the shorter dimension (width) is the depth.
        depth = cabinet.width
        knob_xy = cabinet.center + pull_dir * (depth / 2.0)
        knob_z = cabinet.top / 2.0
        
        # Target 3D positions for the knob.
        p_closed_3d = np.array([knob_xy[0], knob_xy[1], knob_z])
        # Drawer runs 7.0-8.5 cm. Pull to 8 cm.
        p_open_3d = np.array([
            p_closed_3d[0] + pull_dir[0] * 0.08,
            p_closed_3d[1] + pull_dir[1] * 0.08,
            p_closed_3d[2]
        ])
        
        s.note(pull_dir=pull_dir, knob_xy=knob_xy, cabinet_az=cabinet.az)

    # --- 2. Open the Drawer ---
    with step(r, 'open_drawer') as s:
        # Plan grasp for the knob, ensuring it's reachable at both ends of the pull.
        # Knob diameter is 12-15mm; width 3cm is safe.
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
            
        # Move slowly to avoid dragging the cabinet over the table.
        tcp_p, tcp_R = held_knob.tcp_for(p_open_3d, 0)
        r.move_line(tcp_p, tcp_R, 4.0)
        let_go(r, held_knob)

    # --- 3. Put Marker Away ---
    with step(r, 'put_marker') as s:
        # Refresh scene to update marker's position after drawer movement.
        sc = see(r)
        all_objs = sc.all('block') + sc.all('board')
        if len(all_objs) < 2:
            # Try to find at least one object (the marker)
            if len(all_objs) < 1: return s.fail('perception')
            marker = all_objs[0]
        else:
            all_objs.sort(key=lambda b: (b.length * b.width) if (b.length and b.width) else 0, reverse=True)
            marker = all_objs[1]
        
        # The marker must be placed width-wise (across the drawer).
        # Tray center is roughly 5 cm behind the open knob position.
        tray_center_xy = np.array([
            p_open_3d[0] - pull_dir[0] * 0.05,
            p_open_3d[1] - pull_dir[1] * 0.05
        ])
        
        # Tray floor is 1 cm above table. Reference point (underside) at z=0.01.
        # Orient the marker along the cabinet's long axis.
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
        # Grasp the knob at the open position and push back.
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

