from lib3 import *
import numpy as np

def run(r, sk):
    """
    Task: Put the marker away in the drawer.
    1. Perception: Identify the cabinet and the marker.
    2. Open Drawer: Plan a grasp for the knob and pull the drawer open.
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
        
        # Marker might be seen as a block or a board (since it's a cylinder on its side).
        marker = sc.find('block', exclude=(cabinet,))
        if marker is None:
            marker = sc.find('board', exclude=(cabinet,))
        
        if marker is None:
            return s.fail('perception')
        
        # Cabinet geometry
        # normal is the xy unit vector across the long side (width).
        # The front is the side facing the robot base (0,0).
        n = cabinet.normal
        p1 = cabinet.center + (cabinet.width / 2) * n
        p2 = cabinet.center - (cabinet.width / 2) * n
        
        if np.linalg.norm(p1) < np.linalg.norm(p2):
            front_center_xy = p1
            pull_unit_xy = n
        else:
            front_center_xy = p2
            pull_unit_xy = -n
        
        # The knob is at mid-height of the cabinet.
        knob_z = cabinet.top / 2
        
        # The knob sticks out about 20mm. Grasp it on the knob itself.
        knob_grasp_xy = front_center_xy + pull_unit_xy * 0.01
        p_closed_3d = np.array([knob_grasp_xy[0], knob_grasp_xy[1], knob_z])
        
        # Open distance is 7.0-8.5 cm. We pull to 8 cm.
        pull_unit_3d = np.array([pull_unit_xy[0], pull_unit_xy[1], 0])
        p_open_3d = p_closed_3d + pull_unit_3d * 0.08
        
        s.note(front_center=front_center_xy, pull_dir=pull_unit_xy)

    # --- 2. Open the Drawer ---
    with step(r, 'open_drawer') as s:
        # We grasp the knob at mid-height.
        # width=0.03 allows the gripper to fit around the 12-15mm knob.
        grasp_open = plan_grasp(
            r, 
            p_closed_3d, 
            width=0.03, 
            top=knob_z + 0.02, 
            z=knob_z, 
            later=[p_open_3d]
        )
        
        held_knob = grab(r, grasp_open)
        if held_knob is None:
            return s.fail('grasp_miss')
            
        # Move to the open position slowly to avoid dragging the cabinet.
        # tcp_for helps find the TCP position to place the part at the target.
        r.move_line(held_knob.tcp_for(p_open_3d, 0), held_knob.plan.R, 3.0)
        r.let_go(held_knob)

    # --- 3. Put Marker Away ---
    with step(r, 'put_marker') as s:
        # Re-see to find the drawer tray.
        sc = see(r)
        tray = sc.find('tray')
        if tray is None:
            # Fallback: identify the block that is now open.
            tray = sc.find('block', near=p_open_3d[:2], within=0.15)
            if tray is None:
                return s.fail('perception')
        
        # Marker is longer than the drawer's run, so it must go in width-wise (across the tray).
        # Floor of the drawer tray is 1 cm above the table.
        dest_marker = place_in(
            tray, 
            marker, 
            floor=0.01, 
            orient=('axis', across(tray))
        )
        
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
            top=knob_z + 0.02, 
            z=knob_z, 
            later=[p_closed_3d]
        )
        
        held_knob = grab(r, grasp_close)
        if held_knob is None:
            return s.fail('grasp_miss')
            
        # Push the drawer back to its original closed position.
        r.move_line(held_knob.tcp_for(p_closed_3d, 0), held_knob.plan.R, 3.0)
        r.let_go(held_knob)

    return None
