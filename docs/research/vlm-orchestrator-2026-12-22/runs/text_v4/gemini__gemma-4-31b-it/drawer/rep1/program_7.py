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
    KNOB_WIDTH = 0.015
    KNOB_REACH = 0.020
    PULL_DIST = 0.08
    TRAY_FLOOR = 0.010
    GRASP_WIDTH = 0.025  # Slightly wider to ensure we catch the knob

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
        
        # Cabinet geometry: 
        # Front faces robot base. Pull direction (slide_axis) is towards the base.
        center_arr = np.array(cabinet.center)
        unit_to_base = -center_arr / np.linalg.norm(center_arr)
        slide_axis = unit_to_base
        
        # Depth is approximately the shorter dimension of the cabinet block.
        depth = min(cabinet.length, cabinet.width)
        # The knob is on the front panel, sticking out.
        knob_xy = center_arr + slide_axis * (depth / 2 + KNOB_REACH)
        knob_z = cabinet.top / 2
        
        s.note(cabinet_center=cabinet.center, slide_axis=slide_axis, knob_xy=knob_xy)

    # --- Step 1: Open Drawer ---
    with step(r, 'open_drawer') as s:
        # Grasp the knob. Use plan_grasp for a simple fixed target.
        grasp_plan = plan_grasp(r, knob_xy, width=GRASP_WIDTH, top=knob_z, z=knob_z)
        held_knob = grab(r, grasp_plan)
        
        if held_knob is None or not check_holding(r, held_knob)['ok']:
            return s.fail('grasp_miss')
        
        # Pull drawer out.
        target_pull_xy = knob_xy + slide_axis * PULL_DIST
        target_pull = np.array([target_pull_xy[0], target_pull_xy[1], knob_z])
        
        # Maintain current TCP rotation for a straight pull.
        current_R = r.fk(r.q)[1]
        r.move_line(target_pull, current_R, T=3.0)
        let_go(r, held_knob)

    # --- Step 2: Put Marker in Drawer ---
    with step(r, 'place_marker') as s:
        # Look again to refresh part positions and see if the tray is detected.
        sc = see(r)
        tray = sc.find('tray')
        
        # The marker must be placed across the drawer (perpendicular to the slide axis).
        slide_az = np.arctan2(slide_axis[1], slide_axis[0])
        marker_az = slide_az + np.pi/2
        
        # Define target place. We use place_at to avoid 'too_wide' footprint errors.
        if tray is not None:
            tray_center = tray.center
        else:
            # Estimate tray center: halfway between closed and open knob.
            tray_center = knob_xy + slide_axis * (PULL_DIST / 2)
        
        dest = place_at(tray_center, z=TRAY_FLOOR, orient=('axis', marker_az))
        
        # Find the marker again.
        marker_now = sc.find('block', exclude=[])
        # Ensure we don't pick the cabinet.
        if marker_now is not None and np.allclose(marker_now.center, cabinet.center, atol=0.02):
            all_blocks = sc.all('block')
            marker_now = all_blocks[1] if len(all_blocks) > 1 else None
        
        if marker_now is None:
            marker_now = sc.find('board')
            
        if marker_now is None:
            return s.fail('perception')

        # Pick the marker.
        held_marker, why = pick_for(r, marker_now, dest, at='mid')
        if held_marker is None:
            return s.fail(why)
            
        why_put = put(r, held_marker, dest)
        if why_put:
            return s.fail(why_put)

    # --- Step 3: Close Drawer ---
    with step(r, 'close_drawer') as s:
        # Look again to refine the knob's current open position.
        sc = see(r)
        cabinet_now = sc.find('block')
        if cabinet_now is None:
            return s.fail('perception')
            
        center_now = np.array(cabinet_now.center)
        # Recalculate current knob position (it's now shifted by PULL_DIST).
        # The cabinet might have shifted slightly, so we base it on current center.
        unit_to_base = -center_now / np.linalg.norm(center_now)
        depth_now = min(cabinet_now.length, cabinet_now.width)
        knob_xy_open = center_now + unit_to_base * (depth_now / 2 + KNOB_REACH) + unit_to_base * PULL_DIST
        knob_z = cabinet_now.top / 2
        
        grasp_plan = plan_grasp(r, knob_xy_open, width=GRASP_WIDTH, top=knob_z, z=knob_z)
        held_knob = grab(r, grasp_plan)
        
        if held_knob is None or not check_holding(r, held_knob)['ok']:
            return s.fail('grasp_miss')
            
        # Push back to the closed position.
        knob_xy_closed = center_now + unit_to_base * (depth_now / 2 + KNOB_REACH)
        target_push = np.array([knob_xy_closed[0], knob_xy_closed[1], knob_z])
        
        current_R = r.fk(r.q)[1]
        r.move_line(target_push, current_R, T=3.0)
        let_go(r, held_knob)

    return None

