from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the marker away in the drawer.
    1. Open the drawer by grasping the knob and pulling.
    2. Place the marker into the drawer tray.
    3. Close the drawer by grasping the knob and pushing.
    """

    # --- Step 0: Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        # Cabinet is the largest block.
        cabinet = sc.find('block')
        if cabinet is None:
            return s.fail('perception')
        
        # Marker is another block or a board.
        marker = sc.find('block', exclude=[cabinet])
        if marker is None:
            marker = sc.find('board')
        if marker is None:
            return s.fail('perception')
        
        # Determine slide axis.
        # The cabinet's width (shorter side) is the depth (10-12 cm).
        # The front faces the robot base.
        slide_axis = np.array(cabinet.normal)
        # Ensure slide_axis points from the cabinet towards the robot base (the pull direction).
        if np.dot(slide_axis, -np.array(cabinet.center)) < 0:
            slide_axis = -slide_axis
            
        # Knob is at the front panel, sticking out.
        # Cabinet width in the record is the depth of the box.
        # Knob is at center + slide_axis * (depth/2 + knob_reach).
        knob_reach = 0.020  # Average of 18-22 mm
        knob_xy = np.array(cabinet.center) + slide_axis * (cabinet.width / 2 + knob_reach)
        knob_z = cabinet.top / 2
        
        s.note(cabinet_center=cabinet.center, slide_axis=slide_axis, knob_xy=knob_xy)

    # --- Step 1: Open Drawer ---
    with step(r, 'open_drawer') as s:
        # Grasp the knob.
        grasp_plan = plan_grasp(r, knob_xy, width=0.025, top=knob_z, z=knob_z)
        held_knob = grab(r, grasp_plan)
        
        if held_knob is None:
            return s.fail('grasp_miss')
        
        # Pull drawer out along the slide axis.
        # The end stop is 7.0-8.5 cm. We pull it ~8 cm from the closed position.
        pull_dist = 0.08 
        # Target TCP position: closed knob position + slide_axis * pull_dist.
        target_pull_xy = knob_xy + slide_axis * pull_dist
        target_pull = np.array([target_pull_xy[0], target_pull_xy[1], knob_z])
        
        # Maintain current gripper orientation for the pull.
        current_R = r.fk(r.q)[1]
        r.move_line(target_pull, current_R, T=2.5)
        let_go(r, held_knob)

    # --- Step 2: Put Marker in Drawer ---
    with step(r, 'place_marker') as s:
        sc = see(r)
        # Now the drawer should be open and visible as a tray.
        tray = sc.find('tray')
        if tray is None:
            # Fallback: estimate tray position if not seen as a tray.
            tray_center = knob_xy + slide_axis * (pull_dist / 2)
            # Marker must be placed perpendicular to the slide axis.
            slide_az = np.arctan2(slide_axis[1], slide_axis[0])
            dest = place_at(tray_center, z=0.01, orient=('axis', slide_az + np.pi/2))
        else:
            # Marker must be placed perpendicular to the slide axis.
            slide_az = np.arctan2(slide_axis[1], slide_axis[0])
            dest = place_in(tray, marker, floor=0.01, orient=('axis', slide_az + np.pi/2))
        
        # Re-identify marker in the current scene.
        marker_now = sc.find('block', exclude=[]) # Largest remaining block
        if marker_now is None:
            marker_now = sc.find('board')
        if marker_now is None:
            return s.fail('perception')

        held_marker, why = pick_for(r, marker_now, dest)
        if held_marker is None:
            return s.fail(why)
            
        why_put = put(r, held_marker, dest)
        if why_put:
            return s.fail(why_put)

    # --- Step 3: Close Drawer ---
    with step(r, 'close_drawer') as s:
        # The knob is now at the open position.
        knob_xy_open = knob_xy + slide_axis * pull_dist
        
        grasp_plan = plan_grasp(r, knob_xy_open, width=0.025, top=knob_z, z=knob_z)
        held_knob = grab(r, grasp_plan)
        
        if held_knob is None:
            return s.fail('grasp_miss')
            
        # Push the drawer back to the closed position.
        target_push = np.array([knob_xy[0], knob_xy[1], knob_z])
        
        current_R = r.fk(r.q)[1]
        r.move_line(target_push, current_R, T=2.5)
        let_go(r, held_knob)

    return None

