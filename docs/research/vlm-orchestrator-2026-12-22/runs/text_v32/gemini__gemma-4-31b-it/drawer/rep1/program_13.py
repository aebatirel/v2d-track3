from lib3 import *
import numpy as np

def run(r, sk):
    """
    Task: Put the marker away in the drawer.
    1. Perception: Identify the cabinet and the marker.
    2. Open Drawer: Grasp the knob and pull the drawer open carefully.
    3. Place Marker: Pick the marker and place it width-wise in the open tray.
    4. Close Drawer: Grasp the knob and push the drawer closed.
    """

    # --- 1. Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        # Cabinet and marker are seen as 'block' or 'board'.
        all_objs = sc.all('block') + sc.all('board')
        if len(all_objs) < 2:
            return s.fail('perception')
        
        # Cabinet is the largest object.
        all_objs.sort(key=lambda b: (b.length * b.width) if (b.length and b.width) else 0, reverse=True)
        cabinet = all_objs[0]
        marker = all_objs[-1] # Marker is the smallest

        # The cabinet front faces the arm. The pull direction is from the cabinet center 
        # towards the robot's base origin.
        pull_dir = -np.array(cabinet.center)
        pull_dir /= np.linalg.norm(pull_dir)
        
        # Cabinet dimensions: length is front width, width is depth.
        # Depth is approx 10-12 cm. Front panel is at cabinet.center + pull_dir * (depth/2).
        depth = cabinet.width if cabinet.width < cabinet.length else cabinet.length
        dist_to_front = depth / 2.0
        
        # Knob is in the middle of the front panel, sticking out ~20mm.
        knob_xy = np.array(cabinet.center) + pull_dir * (dist_to_front + 0.020)
        knob_z = cabinet.top / 2.0
        
        # 3D points for the knob grasp.
        p_closed_3d = np.array([knob_xy[0], knob_xy[1], knob_z])
        
        # Drawer run distance is 7.0-8.5 cm. We'll pull it open by 7.5 cm.
        open_dist = 0.075
        p_open_3d = p_closed_3d + pull_dir * open_dist
        
        s.note(pull_dir=pull_dir, knob_xy=knob_xy, open_dist=open_dist)

    # --- 2. Open the Drawer ---
    with step(r, 'open_drawer') as s:
        # Plan grasp for the knob.
        grasp_open = plan_grasp(
            r, 
            p_closed_3d, 
            width=0.025, # Use a slightly wider gap to ensure capture
            top=knob_z + 0.01, 
            z=knob_z, 
            later=[p_open_3d]
        )
        
        held_knob = grab(r, grasp_open)
        
        # Verify the grasp using the jaw encoder. 
        # The knob is 12-15mm across. If gap is too wide (>25mm) or too narrow (<10mm), it's a miss.
        if held_knob is None or r.gap() > 0.025 or r.gap() < 0.010:
            return s.fail('grasp_miss')
            
        # Move slowly and linearly to avoid dragging the cabinet.
        tcp_p, tcp_R = held_knob.tcp_for(p_open_3d, 0)
        r.move_line(tcp_p, tcp_R, 5.0)
        let_go(r, held_knob)

    # --- 3. Put Marker Away ---
    with step(r, 'put_marker') as s:
        # Re-perceive to get updated marker position after moving the drawer.
        sc = see(r)
        all_objs = sc.all('block') + sc.all('board')
        if len(all_objs) < 1:
            return s.fail('perception')
        all_objs.sort(key=lambda b: (b.length * b.width) if (b.length and b.width) else 0, reverse=True)
        marker = all_objs[-1]
        
        # The target is the center of the tray while the drawer is open.
        # The tray center shifts by half the open distance.
        tray_center = np.array(cabinet.center) + pull_dir * (open_dist / 2.0)
        
        # Target: inside the tray, placed width-wise (parallel to cabinet front axis).
        # Tray floor is 1 cm above the table.
        dest_marker = place_at(
            tray_center, 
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
            width=0.025, 
            top=knob_z + 0.01, 
            z=knob_z, 
            later=[p_closed_3d]
        )
        
        held_knob = grab(r, grasp_close)
        if held_knob is None or r.gap() > 0.025 or r.gap() < 0.010:
            return s.fail('grasp_miss')
        
        # Push the drawer back slowly to avoid shifting the cabinet.
        tcp_p, tcp_R = held_knob.tcp_for(p_closed_3d, 0)
        r.move_line(tcp_p, tcp_R, 5.0)
        let_go(r, held_knob)

    return None

