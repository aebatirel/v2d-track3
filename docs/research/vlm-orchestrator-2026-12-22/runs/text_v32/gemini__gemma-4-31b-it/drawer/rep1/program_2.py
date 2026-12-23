from lib3 import *
import numpy as np
import math

def run(r, sk):
    """
    Task: Put the marker away in the drawer.
    1. Perception: Identify the cabinet and marker.
    2. Open Drawer: Calculate knob position, grasp it, and pull.
    3. Place Marker: Identify the now-open drawer (tray) and place the marker width-wise.
    4. Close Drawer: Grasp the knob and push it back to the start.
    """
    
    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        parts = sc.all()
        if len(parts) < 2:
            return s.fail('perception')
        
        # Cabinet is the largest block. Marker is the other one (block or board).
        sorted_parts = sorted(parts, key=lambda x: x.radius, reverse=True)
        cabinet = sorted_parts[0]
        marker = sorted_parts[1]
        
        if cabinet.kind != 'block':
            return s.fail('perception')
        
        # Calculate knob position. The cabinet's front faces the robot.
        # cabinet.normal is a unit vector across the long side (axis).
        norm = cabinet.normal
        if np.dot(norm, cabinet.center) < 0:
            norm = -norm # norm now points from front to back
        
        # The knob is at the center of the front panel.
        front_center = cabinet.center - (cabinet.width / 2) * norm
        pull_dir = -norm
        knob_z = cabinet.top / 2
        # Grasp center is slightly in front of the front panel to catch the knob.
        grasp_center = front_center + pull_dir * 0.01
        
        # Store for closing later
        original_knob_pos = front_center

    # 2. Open the Drawer
    with step(r, 'open_drawer') as s:
        # Since the knob is not seen as a separate part, use low-level grasp.
        # Target the knob at mid-height.
        # The drawer pull range is 7-8.5cm. Pulling 8cm is a safe target.
        open_pos = front_center + pull_dir * 0.08
        
        # Define a grasp for the knob. Top-down grasp, width=3cm to be safe.
        # later=[...] helps plan_grasp ensure the grasp is reachable during the pull.
        # Use a simple top-down R for the target.
        target_R = topdown_R(pull_dir[0], pull_dir[1])
        grasp = plan_grasp(r, grasp_center, width=0.03, top=knob_z + 0.01, z=knob_z, 
                           later=[(open_pos, target_R)])
        
        held_knob = grab(r, grasp)
        if held_knob is None:
            return s.fail('grasp_miss')
            
        # Pull the drawer out slowly to avoid dragging the cabinet.
        target_tcp = held_knob.tcp_for(open_pos, 0)
        r.move_line(target_tcp, held_knob.plan.R, 3.0)
        r.let_go(held_knob)

    # 3. Put Marker Away
    with step(r, 'put_marker') as s:
        # Re-see the scene to find the drawer as a 'tray'.
        sc = see(r)
        tray = sc.find('tray')
        if tray is None:
            # Fallback: if not identified as tray, we can't use place_in.
            # But based on descriptions, an open drawer should look like a tray.
            return s.fail('perception')
        
        # The marker must be placed width-wise (perpendicular to tray axis).
        # The drawer floor is 1cm above the table.
        dest_marker = place_in(tray, marker, floor=0.01, orient=('axis', across(tray)))
        
        held_marker, why = pick_for(r, marker, dest_marker)
        if held_marker is None:
            return s.fail(why)
        
        why = put(r, held_marker, dest_marker)
        if why:
            return s.fail(why)

    # 4. Close the Drawer
    with step(r, 'close_drawer') as s:
        # The knob is now at the open_pos.
        # Re-calculate grasp center based on the opened position.
        open_grasp_center = open_pos + pull_dir * 0.01 # Slightly adjust for open state
        # Actually, the knob center shifted by 8cm.
        current_knob_center = original_knob_pos + pull_dir * 0.08
        current_grasp_center = current_knob_center + pull_dir * 0.01
        
        # Grasp to push back. Target is the original closed position.
        target_R = topdown_R(pull_dir[0], pull_dir[1])
        grasp_close = plan_grasp(r, current_grasp_center, width=0.03, top=knob_z + 0.01, z=knob_z,
                                 later=[(original_knob_pos, target_R)])
        
        held_knob, why = grab(r, grasp_close), None # grab doesn't return why
        if held_knob is None:
            return s.fail('grasp_miss')
            
        # Push the drawer back to its original position.
        close_tcp = held_knob.tcp_for(original_knob_pos, 0)
        r.move_line(close_tcp, held_knob.plan.R, 3.0)
        r.let_go(held_knob)

    return None

