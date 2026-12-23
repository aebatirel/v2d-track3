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
    with step(r, 'initial_look') as s:
        sc = see(r)
        # The cabinet is the largest block in the scene.
        cabinet = sc.find('block')
        if cabinet is None:
            return s.fail('perception')
        
        # The marker is the other block (or sometimes a board).
        marker = sc.find('block', exclude=[cabinet])
        if marker is None:
            marker = sc.find('board')
        
        if marker is None:
            return s.fail('perception')
        
        # The cabinet's front faces the robot base.
        # The depth axis (front-to-back) is roughly the vector from the base to the cabinet.
        v_center = np.array(cabinet.center)
        depth_axis = v_center / np.linalg.norm(v_center)
        
        # The knob is at the center of the front panel.
        # The front is about depth/2 from the center of the top.
        # Cabinet depth is 10-12 cm.
        avg_depth = 0.11
        knob_xy = v_center - depth_axis * (avg_depth / 2)
        
        s.note(cabinet_center=cabinet.center, knob_xy=knob_xy)

    # --- Step 1: Open Drawer ---
    with step(r, 'open_drawer') as s:
        # The knob is a small protrusion; to use pick_for, we create a dummy Part.
        class KnobPart:
            def __init__(self, xy, z):
                self.center = xy
                self.top = z
                self.kind = 'block'
                self.radius = 0.01
                self.length = 0.02
                self.width = 0.02
        
        # Knob is at mid-height of the cabinet front (cabinet top is 5.0-5.6 cm).
        knob_part = KnobPart(knob_xy, 0.027)
        
        # Plan to pick the knob.
        pick_place = place_at(knob_xy, z=0.0) # Dummy place for pick planning
        held_knob, why = pick_for(r, knob_part, pick_place, at='mid')
        if held_knob is None:
            return s.fail(why)
        
        # Pull the drawer out along the open direction (-depth_axis).
        # The drawer stop is at 7.0-8.5 cm. Pull by 8 cm.
        pull_dist = 0.08
        target_pos = np.array(held_knob.where(r)) - depth_axis * pull_dist
        
        # Slow, controlled move to avoid dragging the cabinet.
        r.move_line(target_pos, topdown_R(0), T=2.0)
        let_go(r, held_knob)

    # --- Step 2: Put Marker in Drawer ---
    with step(r, 'place_marker') as s:
        sc = see(r)
        # The open drawer should now be seen as a tray.
        tray = sc.find('tray')
        if tray is None:
            # Fallback: use a place_at the estimated location of the open tray.
            # The tray center is behind the knob.
            tray_center = knob_xy - depth_axis * 0.05
            dest = place_at(tray_center, z=0.01)
        else:
            # The marker is longer than the drawer run, so it must be placed across the slide axis.
            # slide_az is the azimuth of the depth axis.
            slide_az = np.arctan2(depth_axis[1], depth_axis[0])
            dest = place_in(tray, marker, floor=0.01, orient=('axis', slide_az + np.pi/2))
        
        # Recapture marker in case it shifted.
        marker = sc.find('block', exclude=[]) # The cabinet might be gone or seen differently
        if marker is None:
            marker = sc.find('board')
        if marker is None:
            return s.fail('perception')

        held_marker, why = pick_for(r, marker, dest)
        if held_marker is None:
            return s.fail(why)
            
        why_put = put(r, held_marker, dest)
        if why_put:
            return s.fail(why_put)

    # --- Step 3: Close Drawer ---
    with step(r, 'close_drawer') as s:
        # We find the cabinet/knob again.
        sc = see(r)
        cabinet = sc.find('block')
        if cabinet is None:
            # Use cached values if not seen.
            v_center = np.array([0.2, 0.0]) # rough fallback
        else:
            v_center = np.array(cabinet.center)
        
        depth_axis = v_center / np.linalg.norm(v_center)
        knob_xy = v_center - depth_axis * (avg_depth / 2)
        
        class KnobPart:
            def __init__(self, xy, z):
                self.center = xy
                self.top = z
                self.kind = 'block'
                self.radius = 0.01
                self.length = 0.02
                self.width = 0.02
        
        knob_part = KnobPart(knob_xy, 0.027)
        pick_place = place_at(knob_xy, z=0.0)
        held_knob, why = pick_for(r, knob_part, pick_place, at='mid')
        if held_knob is None:
            return s.fail(why)
            
        # Push the drawer back in along the close direction (+depth_axis).
        push_dist = 0.08
        target_pos = np.array(held_knob.where(r)) + depth_axis * push_dist
        r.move_line(target_pos, topdown_R(0), T=2.0)
        let_go(r, held_knob)

    return None

