from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the marker away in the drawer.
    1. Open the drawer by grasping the knob and pulling.
    2. Place the marker into the drawer tray.
    3. Close the drawer by grasping the knob and pushing.
    """
    
    # --- Step 1: Perceive and Open Drawer ---
    with step(r, 'open_drawer') as s:
        sc = see(r)
        # The drawer front with its knob should be identified as a 'lid'.
        drawer = sc.find('lid')
        if drawer is None:
            return s.fail('perception')
        
        # The drawer front faces the base, so it opens towards the base.
        # drawer.normal is a unit vector across the long axis of the front.
        # The open direction is the one pointing roughly towards the robot base.
        open_dir = drawer.normal if np.dot(drawer.normal, drawer.center) < 0 else -drawer.normal
        
        # To open, we pick the knob. pick_for with at='top' targets the knob of a lid.
        # We use a simple place_at the center for the pick planning.
        pick_place = place_at(drawer.center)
        held_knob, why = pick_for(r, drawer, pick_place, at='top')
        if held_knob is None:
            return s.fail(why)
        
        # Pull the drawer out by about 8cm.
        # held_knob.where(r) is the reference point (underside of the plate).
        target_pos = held_knob.where(r) + open_dir * 0.08
        # Using a slow, controlled move_line to avoid dragging the cabinet.
        r.move_line(target_pos, topdown_R(0), T=2.0)
        let_go(r, held_knob)

    # --- Step 2: Put Marker in Drawer ---
    with step(r, 'place_marker') as s:
        sc = see(r)
        # Once open, the drawer should be seen as a 'tray'.
        tray = sc.find('tray')
        marker = sc.find('block')
        
        if tray is None or marker is None:
            # If tray not found, it might still be a lid if only the front is visible,
            # but the open drawer is definitely a tray.
            return s.fail('perception')
        
        # The marker is longer than the open part of the drawer, 
        # so it must be placed perpendicular to the drawer's slide axis.
        # tray.axis is the long axis of the tray (the slide direction).
        dest = place_in(tray, marker, floor=0.01, orient=('axis', across(tray.axis)))
        
        held_marker, why = pick_for(r, marker, dest)
        if held_marker is None:
            return s.fail(why)
            
        why_put = put(r, held_marker, dest)
        if why_put:
            return s.fail(why_put)

    # --- Step 3: Close Drawer ---
    with step(r, 'close_drawer') as s:
        sc = see(r)
        # Find the drawer front again.
        drawer = sc.find('lid')
        if drawer is None:
            # Fallback: use the previously found drawer position if perception fails.
            # However, see(r) is generally reliable.
            return s.fail('perception')
            
        # Re-calculate open_dir for consistency.
        open_dir = drawer.normal if np.dot(drawer.normal, drawer.center) < 0 else -drawer.normal
        
        pick_place = place_at(drawer.center)
        held_knob, why = pick_for(r, drawer, pick_place, at='top')
        if held_knob is None:
            return s.fail(why)
            
        # Push the drawer back in.
        # We push it by about 8cm in the opposite direction of opening.
        target_pos = held_knob.where(r) - open_dir * 0.08
        r.move_line(target_pos, topdown_R(0), T=2.0)
        let_go(r, held_knob)

    return None

