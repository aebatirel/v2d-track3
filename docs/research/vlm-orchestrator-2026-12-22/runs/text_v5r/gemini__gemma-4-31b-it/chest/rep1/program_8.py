from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    
    Strategy:
    1. Perceive the lid and the cube.
    2. Calculate the hinge position based on the lid's geometry.
    3. Open the lid by grasping the knob and rotating it about the hinge.
    4. Perceive the open chest (as a tray) and the cube.
    5. Pick the cube and place it inside the chest.
    6. Close the lid by grasping the knob and rotating it back down.
    """
    
    with step(r, 'perception_initial') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')

    # Lid geometry and hinge calculation
    # lid.center is the knob's xy. 
    # lid.axis is the long axis (the chest width). 
    # lid.normal is the short axis (the chest depth).
    # The chest faces the arm, so the hinge (back edge) is further from the base.
    axis_to_hinge = lid.normal if np.dot(lid.normal, lid.center) > 0 else -lid.normal
    # The knob is 1 cm from the front edge. The total depth is lid.width.
    dist_knob_to_hinge = lid.width - 0.01
    hinge_xy = lid.center + dist_knob_to_hinge * axis_to_hinge
    hinge_z = lid.knob.base_top
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    # 1. Open the lid
    with step(r, 'open_lid') as s:
        # Using a Place at the current top height to avoid unreachable errors caused by high hover.
        # pick_for will choose a grasp that allows for the subsequent reorient.
        pick_target = place_at(lid.center, z=lid.top)
        held_lid, why = pick_for(r, lid, pick_target)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open. 
        # angle < 0 pitches the part's top away from the base.
        # ~60 degrees is enough to clear the chest.
        open_angle = -math.pi / 3 
        why = reorient(r, held_lid, angle=open_angle, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        let_go(r, held_lid)

    # 2. Put cube in chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # After opening, the chest should be seen as a tray.
        chest = sc.find('tray')
        # Disambiguate cube from any other block (like the open lid) using original position.
        cube_now = sc.find('block', near=cube.center)
        
        if chest is None or cube_now is None:
            # Fallback if near search fails
            chest = sc.find('tray')
            cube_now = sc.find('block')
            if chest is None or cube_now is None:
                return s.fail('perception')
        
        # Chest floor is 4mm according to description.
        dest = place_in(chest, cube_now, floor=0.004)
            
        held_cube, why = pick_for(r, cube_now, dest)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest)
        if why:
            return s.fail(why)

    # 3. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the open lid. It may be seen as a 'lid' or 'block'.
        lid_open = sc.find('lid', near=lid.center)
        if lid_open is None:
            lid_open = sc.find('block', near=lid.center)
        
        if lid_open is None:
            return s.fail('perception')
        
        # We want to put it back in its original shut position.
        final_place = place_at(lid.center, z=lid.knob.base_top)
        held_lid_close, why = pick_for(r, lid_open, final_place)
        if held_lid_close is None:
            return s.fail(why)
        
        # Rotate the lid back down. 
        # Since the lid was open at ~-60 deg, and we are grasping from above,
        # we pitch the hand towards the base to flatten it.
        close_angle = math.pi / 3
        why = reorient(r, held_lid_close, angle=close_angle, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Final put to ensure it's seated flat.
        why = put(r, held_lid_close, final_place)
        if why:
            return s.fail(why)

    return None
