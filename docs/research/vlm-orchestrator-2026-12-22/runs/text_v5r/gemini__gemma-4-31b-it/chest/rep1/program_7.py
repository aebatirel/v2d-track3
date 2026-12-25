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

    # Lid properties and hinge calculation
    # The lid is hinged along the back top edge of the chest.
    # The knob is 1 cm from the front edge.
    # Axis_back points from the knob (front) toward the hinge (back).
    # Since the chest faces the arm, the back is further from the base.
    axis_back = lid.axis if np.dot(lid.axis, lid.center) > 0 else -lid.axis
    dist_knob_to_hinge = lid.length - 0.01
    hinge_xy = lid.center + dist_knob_to_hinge * axis_back
    hinge_z = lid.knob.base_top
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    # 1. Open the lid
    with step(r, 'open_lid') as s:
        # Use a high target for pick_for to avoid low-altitude reachability issues
        # and ensure the wrist is in a good configuration for the rotation.
        pick_target = place_at(lid.center, z=0.1)
        held_lid, why = pick_for(r, lid, pick_target)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open. 
        # angle < 0 moves the part's top (knob) away from the base.
        # pi/4 (45 degrees) is sufficient to clear the chest height.
        open_angle = -math.pi / 4 
        why = reorient(r, held_lid, angle=open_angle, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        let_go(r, held_lid)

    # 2. Put cube in chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # After opening, the chest should be seen as a tray.
        chest = sc.find('tray')
        # Use the original cube center to disambiguate from the open lid (which might be a block).
        cube_now = sc.find('block', near=cube.center)
        
        if chest is None or cube_now is None:
            chest = sc.find('tray')
            cube_now = sc.find('block')
            if chest is None or cube_now is None:
                return s.fail('perception')
        
        # Chest floor is approx 4mm.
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
        # Find the open lid knob. It may be seen as a 'lid' or a 'block'.
        lid_open = sc.find('lid', near=lid.center)
        if lid_open is None:
            lid_open = sc.find('block', near=lid.center)
        
        if lid_open is None:
            return s.fail('perception')
        
        # Use a target that ensures reachability.
        pick_target_close = place_at(lid_open.center, z=0.1)
        held_lid_close, why = pick_for(r, lid_open, pick_target_close)
        if held_lid_close is None:
            return s.fail(why)
        
        # Rotate the lid back toward the base to close it.
        # angle > 0 turns the part's top towards the base.
        close_angle = math.pi / 4
        why = reorient(r, held_lid_close, angle=close_angle, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Final placement to ensure it is flat.
        final_place = place_at(lid.center, z=lid.knob.base_top)
        why = put(r, held_lid_close, final_place)
        if why:
            return s.fail(why)

    return None
