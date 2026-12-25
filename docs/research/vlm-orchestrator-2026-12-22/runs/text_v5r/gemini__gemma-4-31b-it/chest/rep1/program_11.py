from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    
    Strategy:
    1. Perceive the lid and the cube.
    2. Identify the hinge position at the back edge of the lid.
    3. Open the lid by grasping the knob and swinging it back (reorient).
    4. Perceive the open chest interior (which should appear as a 'tray').
    5. Pick the cube and place it inside the chest using place_in.
    6. Close the lid by grasping the knob again and swinging it back down to 0.
    """
    
    # 1. Initial Perception
    with step(r, 'perception_initial') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')

    # Lid geometry and hinge calculation
    # The lid is a rectangular plate. 'width' is the dimension from front to back.
    # The chest front faces the arm, so the hinge (back edge) is the side furthest from the base.
    # lid.normal is the unit vector across the short axis (depth).
    axis_to_hinge = lid.normal if np.dot(lid.normal, lid.center) > 0 else -lid.normal
    
    # The knob is 1 cm from the front edge. The lid's depth is lid.width.
    # Distance from knob center to hinge = Total depth - 1cm.
    dist_knob_to_hinge = lid.width - 0.01
    hinge_xy = lid.center + dist_knob_to_hinge * axis_to_hinge
    hinge_z = lid.knob.base_top
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # Use a lower hover height. 0.15m was causing 'unreachable' errors 
        # because the arm cannot reach that close to the base at that height.
        # Default hover (z + 0.04) is usually safer for objects near the base.
        pick_target = place_at(lid.center, z=lid.top)
        held_lid, why = pick_for(r, lid, pick_target)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open. 
        # angle > 0 turns the part's top towards the base.
        # Since the hinge is at the back, swinging it 'up and back' makes 
        # the top surface face the arm.
        open_angle = math.pi / 3  # 60 degrees
        why = reorient(r, held_lid, angle=open_angle, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Release the lid while it's open.
        let_go(r, held_lid)

    # 3. Put cube in chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Once open, the chest interior is detected as a 'tray'.
        chest = sc.find('tray')
        # Find the cube again.
        cube_now = sc.find('block', near=cube.center)
        
        if chest is None or cube_now is None:
            # Fallback search
            chest = sc.find('tray')
            cube_now = sc.find('block')
            if chest is None or cube_now is None:
                return s.fail('perception')
        
        # Chest floor is 4mm thick.
        dest = place_in(chest, cube_now, floor=0.004)
            
        held_cube, why = pick_for(r, cube_now, dest)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # The open lid might be seen as 'lid' or 'block'.
        lid_open = sc.find('lid', near=lid.center)
        if lid_open is None:
            lid_open = sc.find('block', near=lid.center)
        
        if lid_open is None:
            return s.fail('perception')
        
        # Target the shut position. Use standard hover height.
        final_place = place_at(lid.center, z=lid.top)
        held_lid_close, why = pick_for(r, lid_open, final_place)
        if held_lid_close is None:
            return s.fail(why)
        
        # Rotate the lid back down to the flat position (angle 0).
        why = reorient(r, held_lid_close, angle=0, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Put it down to ensure it's seated and the arm folds away.
        why = put(r, held_lid_close, final_place)
        if why:
            return s.fail(why)

    return None

