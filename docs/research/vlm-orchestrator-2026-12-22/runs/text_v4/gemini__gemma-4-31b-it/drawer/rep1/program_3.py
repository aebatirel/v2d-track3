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
        # Cabinet front faces the robot base.
        v_center = np.array(cabinet.center)
        unit_v = v_center / np.linalg.norm(v_center)
        
        # Slide axis is across the long side of the cabinet block.
        slide_axis = np.array(cabinet.normal)
        if np.dot(slide_axis, unit_v) < 0:
            slide_axis = -slide_axis
            
        # Knob is at the front panel, sticking out.
        # Cabinet depth is 10-12cm; knob center is approx 4.5cm from cabinet center.
        knob_xy = v_center - slide_axis * 0.045
        knob_z = 0.027 # Mid-height of cabinet (5cm total)
        
        s.note(cabinet_center=cabinet.center, slide_axis=slide_axis, knob_xy=knob_xy)

    # --- Step 1: Open Drawer ---
    with step(r, 'open_drawer') as s:
        # Using plan_grasp/grab because the knob isn't a separate Part seen by see(r).
        grasp_plan = plan_grasp(r, knob_xy, width=0.03, top=knob_z, z=knob_z)
        held_knob = grab(r, grasp_plan)
        
        if held_knob is None or not check_holding(r, held_knob)['ok']:
            return s.fail('grasp_miss')
        
        # Pull drawer out along the slide axis (away from cabinet).
        pull_dist = 0.08 # End stop is 7-8.5cm
        current_pos = np.array(held_knob.where(r))
        target_pull = current_pos - slide_axis * pull_dist
        
        # Move slowly to avoid dragging the cabinet.
        r.move_line(target_pull, topdown_R(0), T=2.0)
        let_go(r, held_knob)

    # --- Step 2: Put Marker in Drawer ---
    with step(r, 'place_marker') as s:
        sc = see(r)
        # Drawer should now be visible as a tray.
        tray = sc.find('tray')
        
        # Marker must be placed perpendicular to the slide axis.
        slide_az = np.arctan2(slide_axis[1], slide_axis[0])
        
        if tray is None:
            # Fallback: Place at estimated open tray center.
            tray_center = knob_xy - slide_axis * 0.05
            dest = place_at(tray_center, z=0.01, orient=('axis', slide_az + np.pi/2))
        else:
            dest = place_in(tray, marker, floor=0.01, orient=('axis', slide_az + np.pi/2))
        
        # Re-identify marker in the new scene.
        marker_now = sc.find('block', exclude=[])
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
        # Knob position has shifted due to the pull.
        knob_xy_open = knob_xy - slide_axis * 0.08
        
        grasp_plan = plan_grasp(r, knob_xy_open, width=0.03, top=knob_z, z=knob_z)
        held_knob = grab(r, grasp_plan)
        
        if held_knob is None or not check_holding(r, held_knob)['ok']:
            return s.fail('grasp_miss')
            
        # Push the drawer back in along the slide axis.
        current_pos = np.array(held_knob.where(r))
        target_push = current_pos + slide_axis * 0.08
        
        r.move_line(target_push, topdown_R(0), T=2.0)
        let_go(r, held_knob)

    return None
