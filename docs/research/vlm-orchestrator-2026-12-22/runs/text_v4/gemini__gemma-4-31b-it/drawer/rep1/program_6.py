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
        
        # Cabinet geometry: 
        # Front faces robot base. Pull direction (slide_axis) is towards the base.
        center_arr = np.array(cabinet.center)
        unit_to_base = -center_arr / np.linalg.norm(center_arr)
        slide_axis = unit_to_base
        
        # Cabinet width (the short side of footprint in lib4) corresponds to the cabinet depth.
        # The front panel is at center + slide_axis * (depth / 2).
        # The knob sticks out about 20mm.
        knob_reach = 0.020 
        knob_xy = center_arr + slide_axis * (cabinet.width / 2 + knob_reach)
        knob_z = cabinet.top / 2
        
        s.note(cabinet_center=cabinet.center, slide_axis=slide_axis, knob_xy=knob_xy)

    # --- Step 1: Open Drawer ---
    with step(r, 'open_drawer') as s:
        # Grasp the knob. 
        # Knob is 12-15mm across; we set grasp width to 20mm.
        grasp_plan = plan_grasp(r, knob_xy, width=0.020, top=knob_z, z=knob_z)
        held_knob = grab(r, grasp_plan)
        
        if held_knob is None or not check_holding(r, held_knob)['ok']:
            return s.fail('grasp_miss')
        
        # Pull drawer out. End stop is 7.0-8.5 cm. Pull ~8 cm.
        pull_dist = 0.08 
        target_pull_xy = knob_xy + slide_axis * pull_dist
        target_pull = np.array([target_pull_xy[0], target_pull_xy[1], knob_z])
        
        # Use move_line for a straight pull to avoid dragging the cabinet.
        # We maintain the current orientation (TCP rotation).
        current_R = r.fk(r.q)[1]
        r.move_line(target_pull, current_R, T=3.0)
        let_go(r, held_knob)

    # --- Step 2: Put Marker in Drawer ---
    with step(r, 'place_marker') as s:
        # Look again to find the tray (the open drawer) and the marker's new position.
        sc = see(r)
        tray = sc.find('tray')
        
        # The marker must be placed across the drawer (perpendicular to the slide axis).
        slide_az = np.arctan2(slide_axis[1], slide_axis[0])
        marker_az = slide_az + np.pi/2
        
        if tray is not None:
            # Floor is 1 cm above table.
            dest = place_in(tray, marker, floor=0.01, orient=('axis', marker_az))
        else:
            # Fallback if tray is not detected: estimate the tray center.
            # Tray center is roughly halfway between the closed and open knob positions.
            tray_center = knob_xy + slide_axis * (pull_dist / 2)
            dest = place_at(tray_center, z=0.01, orient=('axis', marker_az))
        
        # Re-identify the marker in the scene to ensure we have current coordinates.
        marker_now = sc.find('block', exclude=[])
        # Avoid picking the cabinet if it's still seen as a block.
        if marker_now is not None and np.allclose(marker_now.center, cabinet.center, atol=0.01):
            all_blocks = sc.all('block')
            # If there are two blocks, the other one is the marker.
            marker_now = all_blocks[1] if len(all_blocks) > 1 else None
        
        if marker_now is None:
            marker_now = sc.find('board')
            
        if marker_now is None:
            return s.fail('perception')

        # Pick the marker for the calculated destination.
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
        
        grasp_plan = plan_grasp(r, knob_xy_open, width=0.020, top=knob_z, z=knob_z)
        held_knob = grab(r, grasp_plan)
        
        if held_knob is None or not check_holding(r, held_knob)['ok']:
            return s.fail('grasp_miss')
            
        # Push back to the closed position.
        target_push = np.array([knob_xy[0], knob_xy[1], knob_z])
        
        current_R = r.fk(r.q)[1]
        r.move_line(target_push, current_R, T=3.0)
        let_go(r, held_knob)

    return None
