from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    Steps:
    1. Open the hinged lid of the chest by its knob.
    2. Put the cube that lies on the table into the chest.
    3. Swing the lid shut.
    """
    
    # Constants from task description
    CHEST_FLOOR = 0.004  # Floor thickness
    LID_OPEN_ANGLE = -1.5 # Radians (swing back and up)
    LID_CLOSE_ANGLE = 0.0 # Radians (flat)

    with step(r, 'perception_init') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            # In the trace, only lid and cube are seen.
            # The chest itself is not seen as a separate part while shut.
            return s.fail('perception')

    # Calculate hinge position
    # Lid dimensions: length (W) is the side along the hinge, width (D) is depth.
    # Lid center is provided. The hinge is the back edge (farthest from arm base).
    # Based on the trace: 'face_deg' corresponds to the azimuth of the length axis (u).
    u_az = np.deg2rad(lid.box.face_deg if hasattr(lid, 'box') else lid.face_deg)
    u = np.array([np.cos(u_az), np.sin(u_az)])
    v = np.array([-u[1], u[0]])
    
    # v_away is the direction from the chest front to back
    v_away = v if np.dot(v, lid.center) > 0 else -v
    
    # Hinge is at the back edge of the lid plate.
    # The lid width is its depth.
    hinge_xy = lid.center + (lid.width / 2.0) * v_away
    
    # The hinge is at the top edge of the chest walls.
    # In the trace, 'plate_top' is the height of the lid's plate.
    hinge_z = getattr(lid, 'plate_top', lid.top - 0.02) 
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    with step(r, 'open_lid') as s:
        # Pick the lid by the knob. pick_for handles the 'lid' kind.
        # Use a dummy place to verify reachability of the current pose.
        dest_dummy = place_at(lid.center)
        held_lid, why = pick_for(r, lid, dest_dummy)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid open about the hinge.
        res = reorient(r, held_lid, angle=LID_OPEN_ANGLE, pivot=hinge_xyz)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid)

    with step(r, 'place_cube') as s:
        # Look again to find the chest (now seen as a tray) and the cube.
        sc = see(r)
        chest = sc.find('tray')
        if chest is None:
            # Fallback: if still not a tray, try the block nearest to the lid.
            chest = sc.find('block', exclude=[sc.find('block', near=r.tcp())]) # crude
            # Let's try to find any part that looks like the chest base.
            # In practice, once the lid is open, the hollow interior makes it a 'tray'.
            if chest is None:
                return s.fail('perception')
        
        cube = sc.find('block', exclude=[chest])
        if cube is None:
            return s.fail('perception')
        
        # Place cube inside the chest.
        dest_cube = place_in(chest, cube, floor=CHEST_FLOOR)
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why_put = put(r, held_cube, dest_cube)
        if why_put:
            return s.fail(why_put)

    with step(r, 'close_lid') as s:
        # Look again to find the open lid.
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Re-calculate hinge if necessary, though it's fixed.
        # Use updated lid center for the pick.
        dest_dummy = place_at(lid.center)
        held_lid, why = pick_for(r, lid, dest_dummy)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid shut.
        res = reorient(r, held_lid, angle=LID_CLOSE_ANGLE, pivot=hinge_xyz)
        if res:
            return s.fail(res)
            
        let_go(r, held_lid)

    return None

