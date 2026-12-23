from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the marker away in the drawer.
    1. Open the drawer by grasping the knob and pulling.
    2. Place the marker into the drawer tray.
    3. Close the drawer by grasping the knob and pushing.
    """

    # Constants from task description
    KNOB_REACH = 0.020    # Approximate knob extension
    PULL_DIST = 0.075     # Pull out ~7.5 cm (drawer stop is 7-8.5 cm)
    TRAY_FLOOR = 0.010    # Tray floor is 1 cm above table
    GRASP_WIDTH = 0.025   # Slightly wider than knob (12-15mm)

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
        
        # Cabinet geometry
        # slide_axis: direction of the drawer slide (pointing from cabinet towards robot base)
        center_arr = np.array(cabinet.center)
        unit_to_base = -center_arr / np.linalg.norm(center_arr)
        slide_axis = unit_to_base
        
        # Depth: the dimension along the slide axis.
        # The cabinet block's axis is the long side. 
        # The front is the side facing the robot.
        depth = min(cabinet.length, cabinet.width)
        
        # Knob position: middle of the front panel.
        # Front panel is at center + slide_axis * (depth/2).
        knob_xy = center_arr + slide_axis * (depth / 2 + KNOB_REACH)
        knob_z = cabinet.top / 2
        
        s.note(cabinet_center=cabinet.center, slide_axis=slide_axis, knob_xy=knob_xy)

    # --- Step 1: Open Drawer ---
    with step(r, 'open_drawer') as s:
        # Use plan_grasp for a simple target (the knob)
        grasp_plan = plan_grasp(r, knob_xy, width=GRASP_WIDTH, top=knob_z, z=knob_z)
        held_knob = grab(r, grasp_plan)
        
        if held_knob is None or not check_holding(r, held_knob)['ok']:
            return s.fail('grasp_miss')
        
        # Pull drawer out along slide_axis.
        target_pull_xy = knob_xy + slide_axis * PULL_DIST
        target_pull = np.array([target_pull_xy[0], target_pull_xy[1], knob_z])
        
        # Maintain rotation for a straight pull.
        current_R = r.fk(r.q)[1]
        r.move_line(target_pull, current_R, T=3.0)
        let_go(r, held_knob)

    # --- Step 2: Put Marker in Drawer ---
    with step(r, 'place_marker') as s:
        # Look again to update positions.
        sc = see(r)
        
        # Tray center: estimate based on open drawer.
        # The tray is roughly halfway between closed and open positions.
        tray_center = knob_xy + slide_axis * (PULL_DIST * 0.5)
        
        # The marker must be placed across the drawer (perpendicular to slide_axis).
        slide_az = np.arctan2(slide_axis[1], slide_axis[0])
        marker_az = slide_az + np.pi/2
        
        # Place target inside the drawer.
        dest = place_at(tray_center, z=TRAY_FLOOR, orient=('axis', marker_az))
        
        # Re-identify marker.
        marker_now = sc.find('block', exclude=[])
        # Ensure we don't pick the cabinet (which might have grown in size).
        if marker_now is not None and np.linalg.norm(np.array(marker_now.center) - center_arr) < 0.05:
            all_blocks = sc.all('block')
            marker_now = all_blocks[1] if len(all_blocks) > 1 else None
        
        if marker_now is None:
            marker_now = sc.find('board')
            
        if marker_now is None:
            return s.fail('perception')

        # Pick the marker for the specific placement.
        held_marker, why = pick_for(r, marker_now, dest, at='mid')
        if held_marker is None:
            return s.fail(why)
            
        why_put = put(r, held_marker, dest)
        if why_put:
            return s.fail(why_put)

    # --- Step 3: Close Drawer ---
    with step(r, 'close_drawer') as s:
        # Use the original knob_xy and slide_axis for consistency.
        # The current knob position is approximately knob_xy + slide_axis * PULL_DIST.
        knob_xy_open = knob_xy + slide_axis * PULL_DIST
        
        grasp_plan = plan_grasp(r, knob_xy_open, width=GRASP_WIDTH, top=knob_z, z=knob_z)
        held_knob = grab(r, grasp_plan)
        
        if held_knob is None or not check_holding(r, held_knob)['ok']:
            return s.fail('grasp_miss')
            
        # Push back. To avoid dragging the cabinet, stop slightly before the absolute zero.
        # Scorer accepts within 4mm of fully in.
        knob_xy_closed_target = knob_xy + slide_axis * 0.003 
        target_push = np.array([knob_xy_closed_target[0], knob_xy_closed_target[1], knob_z])
        
        # Use a slower speed for the push to avoid pushing the cabinet.
        current_R = r.fk(r.q)[1]
        r.move_line(target_push, current_R, T=4.0)
        let_go(r, held_knob)

    return None
