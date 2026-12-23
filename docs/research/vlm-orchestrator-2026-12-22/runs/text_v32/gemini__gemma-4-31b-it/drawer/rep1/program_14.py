from lib3 import *
import numpy as np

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
        else:
            # Fallback: Use cabinet center and its normal (vector across the long side).
            # The front faces the robot, so the pull direction is roughly -cabinet.center.
            norm = cabinet.normal
            if norm is None:
                return s.fail('perception')
            norm = np.array(norm)
            if np.dot(norm, -np.array(cabinet.center)) < 0:
                norm = -norm
            # Depth is the smaller dimension (10-12 cm).
            depth = cabinet.width if (cabinet.width and cabinet.length and cabinet.width < cabinet.length) else 0.11
            knob_xy = np.array(cabinet.center) + norm * (depth / 2.0)
        
        # The marker is the other 'block' on the table.
        marker = sc.find('block', exclude=[cabinet])
        if marker is None:
            return s.fail('perception')
        
        # Pull direction is the unit vector from cabinet center to the knob.
        pull_dir_2d = knob_xy - np.array(cabinet.center)
        pull_dir_2d /= np.linalg.norm(pull_dir_2d)
        pull_dir_3d = np.array([pull_dir_2d[0], pull_dir_2d[1], 0])
        
        # Knob height is approx mid-height of the cabinet.
        knob_z = cabinet.top / 2.0
        p_closed_3d = np.array([knob_xy[0], knob_xy[1], knob_z])
        
        # Open distance: drawer slides out 7.0-8.5 cm.
        open_dist = 0.075
        p_open_3d = p_closed_3d + pull_dir_3d * open_dist
        
        s.note(pull_dir=pull_dir_2d, knob_xy=knob_xy, open_dist=open_dist)

    # --- 2. Open the Drawer ---
    with step(r, 'open_drawer') as s:
        # Plan a grasp for the knob. Width 3cm to ensure it captures the 1.2-1.5cm knob.
        grasp_open = plan_grasp(
            r, 
            knob_xy, 
            width=0.03, 
            top=knob_z + 0.01, 
            z=knob_z, 
            later=[p_open_3d]
        )
        
        held_knob = grab(r, grasp_open)
        # Check if the knob was actually grabbed using the jaw encoder.
        if held_knob is None or r.gap() > 0.025 or r.gap() < 0.010:
            return s.fail('grasp_miss')
            
        # Move slowly and linearly along the drawer's axis to prevent the cabinet from sliding.
        tcp_p, tcp_R = held_knob.tcp_for(p_open_3d, 0)
        r.move_line(tcp_p, tcp_R, T=5.0)
        let_go(r, held_knob)

    # --- 3. Put Marker Away ---
    with step(r, 'put_marker') as s:
        # Re-perceive to account for any shifts.
        sc = see(r)
        marker = sc.find('block', exclude=[cabinet])
        if marker is None:
            return s.fail('perception')
        
        # Tray center: the tray is ~10cm long. Its center is ~5cm behind the front panel.
        # When open by 7.5cm, the center is at knob_xy + pull_dir * (0.075 - 0.05).
        tray_center = knob_xy + pull_dir_2d * (open_dist - 0.05)
        
        # Marker must be placed width-wise (parallel to cabinet front).
        # cabinet.az is the azimuth of the long axis.
        dest_marker = place_at(
            tray_center, 
            z=0.01, # Tray floor is 1cm above table
            orient=('axis', float(cabinet.az))
        )
        
        # Pick the marker and place it in the drawer.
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
            width=0.03, 
            top=knob_z + 0.01, 
            z=knob_z, 
            later=[p_closed_3d]
        )
        
        held_knob = grab(r, grasp_close)
        if held_knob is None or r.gap() > 0.025 or r.gap() < 0.010:
            return s.fail('grasp_miss')
        
        # Push the drawer back linearly and slowly.
        tcp_p, tcp_R = held_knob.tcp_for(p_closed_3d, 0)
        r.move_line(tcp_p, tcp_R, T=5.0)
        let_go(r, held_knob)

    return None

