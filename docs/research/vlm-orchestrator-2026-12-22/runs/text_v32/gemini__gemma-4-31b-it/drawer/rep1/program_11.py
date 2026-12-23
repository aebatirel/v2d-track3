from lib3 import *
import numpy as np

def run(r, sk):
    """
    Task: Put the marker away in the drawer.
    1. Perception: Identify the cabinet and the marker.
    2. Open Drawer: Securely grasp the knob and pull the drawer open.
    3. Place Marker: Pick the marker and place it width-wise in the drawer's tray.
    4. Close Drawer: Securely grasp the knob and push the drawer closed.
    """

    # --- 1. Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Cabinet and marker are usually seen as 'block' or 'board'.
        all_objs = sc.all('block') + sc.all('board')
        
        if len(all_objs) < 2:
            return s.fail('perception')
            
        # Sort by area to distinguish cabinet (largest) from marker.
        all_objs.sort(key=lambda b: (b.length * b.width) if (b.length and b.width) else 0, reverse=True)
        cabinet = all_objs[0]
        marker = all_objs[1]

        # Pull direction is the cabinet's short axis (normal), adjusted to point toward the arm's base.
        pull_dir = cabinet.normal
        if np.dot(pull_dir, -cabinet.center) < 0:
            pull_dir = -pull_dir
        
        # The knob is on the front panel. The box's short dimension (width) is the depth.
        # Knob center is roughly half the depth from the box center, plus half the stick-out (~1cm).
        depth = cabinet.width
        knob_xy = cabinet.center + pull_dir * (depth / 2.0 + 0.01)
        knob_z = cabinet.top / 2.0
        
        # Target 3D positions for the knob.
        p_closed_3d = np.array([knob_xy[0], knob_xy[1], knob_z])
        # Drawer runs 7.0-8.5 cm. Pull to 7.5 cm.
        p_open_3d = p_closed_3d + pull_dir * 0.075
        
        s.note(pull_dir=pull_dir, knob_xy=knob_xy, cabinet_az=cabinet.az)

    # --- 2. Open the Drawer ---
    with step(r, 'open_drawer') as s:
        # Use a slightly narrower width for the knob grasp to ensure a firm grip.
        grasp_open = plan_grasp(
            r, 
            p_closed_3d, 
            width=0.02, 
            top=knob_z + 0.01, 
            z=knob_z, 
            later=[p_open_3d]
        )
        
        held_knob = grab(r, grasp_open)
        
        # Verify we actually caught the knob by checking the jaw gap.
        # A fully closed jaw (miss) would have a gap around 0-5mm.
        # The knob is 12-15mm.
        if held_knob is None or r.gap() < 0.010:
            return s.fail('grasp_miss')
            
        # Move slowly to avoid dragging the cabinet.
        tcp_p, tcp_R = held_knob.tcp_for(p_open_3d, 0)
        r.move_line(tcp_p, tcp_R, 5.0)
        let_go(r, held_knob)

    # --- 3. Put Marker Away ---
    with step(r, 'put_marker') as s:
        # Refresh scene to get current marker position.
        sc = see(r)
        all_objs = sc.all('block') + sc.all('board')
        if len(all_objs) < 1:
            return s.fail('perception')
        
        # Find the marker again (smallest of the large blocks).
        all_objs.sort(key=lambda b: (b.length * b.width) if (b.length and b.width) else 0, reverse=True)
        marker = all_objs[-1] if len(all_objs) > 1 else all_objs[0]
        
        # The marker must be placed width-wise (across the drawer).
        # The tray center is the cabinet's center.
        tray_center_xy = cabinet.center
        
        # Tray floor is 1 cm above table. Orient the marker along the cabinet's long axis.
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
            width=0.02, 
            top=knob_z + 0.01, 
            z=knob_z, 
            later=[p_closed_3d]
        )
        
        held_knob = grab(r, grasp_close)
        if held_knob is None or r.gap() < 0.010:
            return s.fail('grasp_miss')
        
        # Push the drawer back slowly to the closed position.
        tcp_p, tcp_R = held_knob.tcp_for(p_closed_3d, 0)
        r.move_line(tcp_p, tcp_R, 5.0)
        let_go(r, held_knob)

    return None

