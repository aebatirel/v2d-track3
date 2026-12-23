from lib3 import *
import numpy as np
import math

def run(r, sk):
    """
    Task: Put the marker away in the drawer.
    1. Perception: Identify the cabinet and marker.
    2. Open Drawer: Locate the knob on the front panel and pull it out.
    3. Place Marker: Place the marker width-wise into the opened drawer tray.
    4. Close Drawer: Grasp the knob and push the drawer back to the closed position.
    """

    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        parts = sc.all()
        if len(parts) < 2:
            return s.fail('perception')
        
        # The cabinet is the largest block. The marker is the other one.
        # Sort by area/radius to distinguish them.
        sorted_parts = sorted(parts, key=lambda x: x.radius, reverse=True)
        cabinet = sorted_parts[0]
        marker = sorted_parts[1]
        
        if cabinet.kind != 'block':
            # In some cases, if the knob is very prominent, it might be seen as a lid.
            # But we expect the main body to be a block.
            pass
        
        # Cabinet geometry: 
        # length (long side) is the cabinet width.
        # width (short side) is the cabinet depth.
        # cabinet.axis is the width direction, cabinet.normal is the depth direction.
        n = cabinet.normal
        
        # The front panel is the one closer to the robot base (0,0).
        p1 = cabinet.center + (cabinet.width / 2) * n
        p2 = cabinet.center - (cabinet.width / 2) * n
        
        if np.linalg.norm(p1) < np.linalg.norm(p2):
            front_center = p1
            pull_dir = n
        else:
            front_center = p2
            pull_dir = -n
        
        # Pull direction is from cabinet center to front center.
        # We should pull further out from the front panel.
        pull_unit = pull_dir / np.linalg.norm(pull_dir)
        
        # Knob is at mid-height of the front panel.
        knob_z = cabinet.top / 2
        
        # Store for closing later
        original_knob_pos = front_center

    # 2. Open the Drawer
    with step(r, 'open_drawer') as s:
        # Target pull distance: 8cm (within the 7-8.5cm range).
        open_pos = front_center + pull_unit * 0.08
        
        # Use a top-down grasp for the knob.
        # The knob is 12-15mm across. Width=0.03 allows the jaws to wrap it.
        # Azimuth for the gripper should be aligned with the pull direction.
        pull_az = math.atan2(pull_unit[1], pull_unit[0])
        target_R = topdown_R(pull_az)
        
        # Plan grasp centered on the knob, ensuring it is reachable during the pull.
        grasp = plan_grasp(r, front_center, width=0.03, top=knob_z + 0.01, z=knob_z, 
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
        # Re-see the scene to find the opened drawer (which should look like a tray).
        sc = see(r)
        tray = sc.find('tray')
        if tray is None:
            # Fallback: look for a block near the open position if not classified as tray.
            tray = sc.find('block', near=open_pos, within=0.15)
            if tray is None:
                return s.fail('perception')
        
        # Marker must be placed width-wise (perpendicular to the drawer's long axis).
        # The drawer floor is 1cm above the table.
        # We use across(tray) to get the azimuth square to the drawer's long axis.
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
        current_knob_center = open_pos
        
        # Target is the original closed position.
        pull_az = math.atan2(pull_unit[1], pull_unit[0])
        target_R = topdown_R(pull_az)
        
        # Plan grasp to push it back.
        grasp_close = plan_grasp(r, current_knob_center, width=0.03, top=knob_z + 0.01, z=knob_z,
                                 later=[(original_knob_pos, target_R)])
        
        held_knob = grab(r, grasp_close)
        if held_knob is None:
            return s.fail('grasp_miss')
            
        # Push the drawer back to its original position.
        close_tcp = held_knob.tcp_for(original_knob_pos, 0)
        r.move_line(close_tcp, held_knob.plan.R, 3.0)
        r.let_go(held_knob)

    return None
