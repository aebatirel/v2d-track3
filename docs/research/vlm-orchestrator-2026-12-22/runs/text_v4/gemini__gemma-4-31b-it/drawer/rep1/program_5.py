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
        
        # The cabinet is a box. Its depth is the shorter side (width).
        # The front faces the robot base.
        # Slide axis (pull direction) is from the cabinet center towards the robot base.
        # The cabinet's normal is the axis across the long side (width), which is the depth axis.
        slide_axis = np.array(cabinet.normal)
        # Ensure slide_axis points towards the base (approx (0,0)).
        if np.dot(slide_axis, np.array(cabinet.center)) > 0:
            slide_axis = -slide_axis
            
        # The front panel is on the side of the slide_axis.
        # Front panel is at center - slide_axis * (depth/2) if slide_axis points towards base?
        # Let's be careful: slide_axis is the direction we PULL.
        # So the front panel is "behind" the pull direction relative to the center.
        # knob_xy = center + (pull_direction * -depth/2) + (pull_direction * -knob_reach)
        # Wait, if slide_axis is PULL (towards base), the knob is at the front.
        # The distance from center to front is cabinet.width / 2.
        # To get to the knob from the center, we go in the PULL direction's opposite? 
        # No, if the cabinet is at x=0.2, pull is -x. Front is at x=0.15. 
        # 0.2 + (-1) * (0.1/2) = 0.15.
        # The knob is even further in the pull direction.
        knob_reach = 0.020 
        knob_xy = np.array(cabinet.center) + slide_axis * (-cabinet.width / 2 - knob_reach)
        # Actually, looking at the logic: if we pull in slide_axis direction, 
        # the knob is at the very front. 
        # Let's use a simpler approach: the front is the side closest to the base.
        # The distance from center to front is width/2.
        # knob_xy = center + (unit_vector_to_base * (width/2 + reach))
        unit_to_base = -np.array(cabinet.center) / np.linalg.norm(cabinet.center)
        knob_xy = np.array(cabinet.center) + unit_to_base * (cabinet.width / 2 + knob_reach)
        # Recalculate slide_axis as the pull direction (unit_to_base).
        slide_axis = unit_to_base
        
        knob_z = cabinet.top / 2
        s.note(cabinet_center=cabinet.center, slide_axis=slide_axis, knob_xy=knob_xy)

    # --- Step 1: Open Drawer ---
    with step(r, 'open_drawer') as s:
        # Grasp the knob. 
        # We use plan_grasp and grab because the knob is not a separate Part.
        # A width of 15-20mm should fit the 12-15mm knob.
        grasp_plan = plan_grasp(r, knob_xy, width=0.018, top=knob_z, z=knob_z)
        held_knob = grab(r, grasp_plan)
        
        # Check if actually held.
        if not check_holding(r, held_knob)['ok']:
            return s.fail('grasp_miss')
        
        # Pull drawer out. End stop is 7-8.5 cm. Pull ~8 cm.
        pull_dist = 0.08 
        target_pull_xy = knob_xy + slide_axis * pull_dist
        target_pull = np.array([target_pull_xy[0], target_pull_xy[1], knob_z])
        
        # Use move_line to avoid dragging.
        current_R = r.fk(r.q)[1]
        r.move_line(target_pull, current_R, T=3.0)
        let_go(r, held_knob)

    # --- Step 2: Put Marker in Drawer ---
    with step(r, 'place_marker') as s:
        sc = see(r)
        # Find tray (open drawer).
        tray = sc.find('tray')
        
        # Marker must be placed perpendicular to slide axis.
        slide_az = np.arctan2(slide_axis[1], slide_axis[0])
        marker_az = slide_az + np.pi/2
        
        if tray is not None:
            dest = place_in(tray, marker, floor=0.01, orient=('axis', marker_az))
        else:
            # Fallback to estimated tray center.
            tray_center = knob_xy + slide_axis * (pull_dist / 2)
            dest = place_at(tray_center, z=0.01, orient=('axis', marker_az))
        
        # Re-identify marker.
        marker_now = sc.find('block', exclude=[])
        if marker_now is None or marker_now.center == cabinet.center:
             # If cabinet is still largest block, find the other one.
             all_blocks = sc.all('block')
             marker_now = all_blocks[1] if len(all_blocks) > 1 else sc.find('board')
        
        if marker_now is None:
            return s.fail('perception')

        # Use pick_for with at='mid' to avoid 'too_wide' errors.
        held_marker, why = pick_for(r, marker_now, dest, at='mid')
        if held_marker is None:
            return s.fail(why)
            
        why_put = put(r, held_marker, dest)
        if why_put:
            return s.fail(why_put)

    # --- Step 3: Close Drawer ---
    with step(r, 'close_drawer') as s:
        # The knob is now at the open position.
        knob_xy_open = knob_xy + slide_axis * pull_dist
        
        grasp_plan = plan_grasp(r, knob_xy_open, width=0.018, top=knob_z, z=knob_z)
        held_knob = grab(r, grasp_plan)
        
        if not check_holding(r, held_knob)['ok']:
            return s.fail('grasp_miss')
            
        # Push back to the closed position.
        target_push = np.array([knob_xy[0], knob_xy[1], knob_z])
        
        current_R = r.fk(r.q)[1]
        r.move_line(target_push, current_R, T=3.0)
        let_go(r, held_knob)

    return None
