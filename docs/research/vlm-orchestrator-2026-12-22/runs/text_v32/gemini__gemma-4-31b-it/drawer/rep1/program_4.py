from lib3 import *
import numpy as np
import math

def run(r, sk):
    """
    Task: Put the marker away in the drawer.
    1. Perception: Identify the cabinet and the marker.
    2. Open Drawer: Locate the knob, plan a grasp, and pull the drawer out.
    3. Place Marker: Pick the marker and place it width-wise in the tray.
    4. Close Drawer: Grasp the knob and push the drawer back to closed.
    """

    # --- 1. Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        # Cabinet is the largest block, marker is the other block.
        cabinet = sc.find('block')
        if cabinet is None:
            return s.fail('perception')
        
        marker = sc.find('block', exclude=(cabinet,))
        if marker is None:
            return s.fail('perception')
        
        # Cabinet geometry: 
        # axis: long side (width), normal: short side (depth)
        n = cabinet.normal
        p1 = cabinet.center + (cabinet.width / 2) * n
        p2 = cabinet.center - (cabinet.width / 2) * n
        
        # The front panel is the one closer to the robot base (0,0).
        if np.linalg.norm(p1) < np.linalg.norm(p2):
            front_center_xy = p1
            pull_unit_xy = n
        else:
            front_center_xy = p2
            pull_unit_xy = -n
        
        # Heights
        knob_z = cabinet.top / 2
        
        # 3D Points for the knob
        p_closed_3d = np.array([front_center_xy[0], front_center_xy[1], knob_z])
        
        # Open distance is 7.0-8.5 cm. We pull to 8 cm.
        p_open_3d = p_closed_3d + pull_unit_xy * 0.08
        
        # To avoid dragging the cabinet, we should pull it slowly.
        # We'll use these coordinates for grasping and moving.
        s.note(front_center=front_center_xy, pull_dir=pull_unit_xy)

    # --- 2. Open the Drawer ---
    with step(r, 'open_drawer') as s:
        # The knob is a small round object. We grasp it at mid-height.
        # plan_grasp expects 3D points for center and later poses.
        # width=0.03 allows the gripper to fit around the 12-15mm knob.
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
            
        # Move to the open position slowly.
        r.move_line(held_knob.tcp_for(p_open_3d, 0), held_knob.plan.R, 3.0)
        r.let_go(held_knob)

    # --- 3. Put Marker Away ---
    with step(r, 'put_marker') as s:
        # Re-see to find the drawer tray.
        sc = see(r)
        tray = sc.find('tray')
        if tray is None:
            # Fallback to block near the open position.
            tray = sc.find('block', near=p_open_3d[:2], within=0.15)
            if tray is None:
                return s.fail('perception')
        
        # Marker is longer than the drawer's run, so it must go in width-wise.
        # Floor is 1 cm above the table.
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
        # The knob is now at p_open_3d.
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
            
        # Push the drawer back to its original position.
        r.move_line(held_knob.tcp_for(p_closed_3d, 0), held_knob.plan.R, 3.0)
        r.let_go(held_knob)

    return None

