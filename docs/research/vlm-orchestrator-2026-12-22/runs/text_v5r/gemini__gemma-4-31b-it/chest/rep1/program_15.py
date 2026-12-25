from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    
    Strategy:
    1. Perceive the lid and the cube.
    2. Identify the hinge position at the back edge of the lid.
    3. Open the lid by grasping the knob and swinging it back (away from the arm) using reorient.
       To avoid 'unreachable' errors, we lift the arm before the swing and use a safer angle.
    4. Perceive the chest interior (as a 'tray') and the cube.
    5. Pick the cube and place it inside the chest.
    6. Close the lid by grasping the knob and swinging it back down to flat.
    """
    
    # 1. Initial Perception
    with step(r, 'perception_initial') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')

    # The chest front faces the arm.
    # lid.normal is the unit vector across the long side (depth axis).
    # The knob (lid.center) is 1 cm from the front edge.
    
    # Determine direction from knob to hinge (pointing away from the base).
    # If the chest front faces the base, the hinge is the point furthest from the base.
    direction = lid.normal if np.dot(lid.normal, lid.center) > 0 else -lid.normal
    
    # Dist from knob to hinge is total depth minus 1 cm offset from front.
    dist_knob_to_hinge = lid.width - 0.01
    hinge_xy = lid.center + dist_knob_to_hinge * direction
    
    # Hinge height is the top of the chest's base plate.
    hinge_z = lid.knob.base_top 
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # Use a low hover for the pick to keep the grasp search flexible.
        open_place = place_at(lid.center, z=lid.top, hover=lid.top + 0.02)
        
        held_lid, why = pick_for(r, lid, open_place)
        if held_lid is None:
            return s.fail(why)
        
        # IMPORTANT: Lift the arm higher before reorienting. 
        # The SO-101 often hits joint limits or unreachable poses if the arc is too low.
        r.lift(0.05)
        
        # Open the lid by swinging the knob away from the base.
        # Positive angle turns top towards base; negative turns it away.
        # 70 degrees is sufficient for a small cube to enter the chest.
        open_angle = -math.radians(70) 
        why = reorient(r, held_lid, angle=open_angle, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        let_go(r, held_lid)

    # 3. Put cube in chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Chest interior is identified as a 'tray'.
        chest = sc.find('tray')
        cube_now = sc.find('block', near=cube.center)
        
        if chest is None or cube_now is None:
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
        # Look for the lid again; it may be seen as 'lid' or 'block' when open.
        lid_open = sc.find('lid', near=lid.center)
        if lid_open is None:
            lid_open = sc.find('block', near=lid.center)
        
        if lid_open is None:
            return s.fail('perception')
        
        # Pick the knob again to swing it shut.
        close_place = place_at(lid_open.center, z=lid_open.top, hover=lid_open.top + 0.02)
        held_lid_close, why = pick_for(r, lid_open, close_place)
        if held_lid_close is None:
            return s.fail(why)
        
        # Lift slightly before the closing swing.
        r.lift(0.03)
        
        # Rotate the lid back down to flat (angle 0).
        why = reorient(r, held_lid_close, angle=0, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Set down the lid and fold the arm away.
        final_place = place_at(lid_open.center, z=lid_open.top, hover=lid_open.top + 0.02)
        why = put(r, held_lid_close, final_place)
        if why:
            return s.fail(why)

    return None
