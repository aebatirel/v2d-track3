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
        
        # Cabinet and marker are seen as 'block' or 'board'.
        all_objs = sc.all('block') + sc.all('board')
        if len(all_objs) < 2:
            return s.fail('perception')
            
        # Sort by area to distinguish cabinet (largest) from marker (smaller).
        # Area is approximated by length * width.
        all_objs.sort(key=lambda b: (b.length * b.width) if (b.length and b.width) else 0, reverse=True)
        cabinet = all_objs[0]
        marker = all_objs[1]

        # Cabinet geometry:
        # The long axis (length) is the width of the cabinet.
        # The short axis (width/normal) is the depth of the cabinet.
        # The front faces the robot (base origin).
        pull_dir = cabinet.normal
        # Ensure pull_dir points from cabinet center toward the arm's base (approx -cabinet.center)
        if np.dot(pull_dir, -cabinet.center) < 0:
            pull_dir = -pull_dir
        
        # Knob position:
        # Distance from center to front panel is cabinet.width / 2.
        # The knob sticks out approx 20 mm.
        dist_to_knob = (cabinet.width / 2.0) + 0.020
        knob_xy = cabinet.center + pull_dir * dist_to_knob
        knob_z = cabinet.top / 2.0
        
        # 3D points for the knob grasp center.
        p_closed_3d = np.array([knob_xy[0], knob_xy[1], knob_z])
        # Pull the drawer open by 7.5 cm.
        p_open_3d = np.array([
            knob_xy[0] + pull_dir[0] * 0.075,
            knob_xy[1] + pull_dir[1] * 0.075,
            knob_z
        ])
        
        s.note(pull_dir=pull_dir, knob_xy=knob_xy, cabinet_az=cabinet.az)

    # --- 2. Open the Drawer ---
    with step(r, 'open_drawer') as s:
        # Plan grasp for the knob. The knob is 12-15mm across; 20mm gripper width is safe.
        grasp_open = plan_grasp(
            r, 
            p_closed_3d, 
            width=0.02, 
            top=knob_z + 0.01, 
            z=knob_z, 
            later=[p_open_3d]
        )
        
        held_knob = grab(r, grasp_open)
        
        # Check if we actually grasped the knob.
        # Knob radius is ~6-7mm. If gap < 10mm, we might have missed or crushed it.
        if held_knob is None or r.gap() < 0.010:
            return s.fail('grasp_miss')
            
        # Move slowly along a straight line to avoid dragging the cabinet.
        tcp_p, tcp_R = held_knob.tcp_for(p_open_3d, 0)
        r.move_line(tcp_p, tcp_R, 5.0)
        let_go(r, held_knob)

    # --- 3. Put Marker Away ---
    with step(r, 'put_marker') as s:
        # Re-perceive to get updated marker position.
        sc = see(r)
        all_objs = sc.all('block') + sc.all('board')
        if len(all_objs) < 1:
            return s.fail('perception')
        
        # Marker is the smallest block.
        all_objs.sort(key=lambda b: (b.length * b.width) if (b.length and b.width) else 0, reverse=True)
        marker = all_objs[-1]
        
        # Target: Center of the drawer tray, placed width-wise (parallel to cabinet.axis).
        # Tray floor is 1 cm above the table.
        dest_marker = place_at(
            cabinet.center, 
            z=0.01, 
            orient=('axis', float(cabinet.az))
        )
        
        # Pick the marker and place it.
        held_marker, why = pick_for(r, marker, dest_marker)
        if held_marker is None:
            return s.fail(why)
        
        why = put(r, held_marker, dest_marker)
        if why:
            return s.fail(why)

    # --- 4. Close the Drawer ---
    with step(r, 'close_drawer') as s:
        # Plan grasp for the knob at the open position.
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
        
        # Push the drawer back slowly.
        tcp_p, tcp_R = held_knob.tcp_for(p_closed_3d, 0)
        r.move_line(tcp_p, tcp_R, 5.0)
        let_go(r, held_knob)

    return None
