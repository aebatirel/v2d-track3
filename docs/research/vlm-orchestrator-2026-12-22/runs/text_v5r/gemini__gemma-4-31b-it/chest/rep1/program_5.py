from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    
    Strategy:
    1. Perceive the lid and the cube.
    2. Open the lid by grasping the knob and rotating it about the hinge using reorient.
       We use a slightly smaller angle (60 deg) to increase reachability.
    3. Perceive the open chest as a tray and the cube.
    4. Pick the cube and place it inside the chest.
    5. Close the lid by grasping the knob and rotating it back to 0 degrees.
    """
    
    with step(r, 'perception_initial') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')

    # The lid is hinged at the back edge of the chest.
    # The knob is approx 1cm from the front edge of the lid.
    # Lid length is roughly 9cm. Overhang is 3mm.
    # Distance from knob to hinge: lid.length - 0.01 (knob offset) - 0.003 (overhang).
    axis_away = lid.axis if np.dot(lid.axis, lid.center) > 0 else -lid.axis
    hinge_dist = lid.length - 0.013
    hinge_xy = lid.center + hinge_dist * axis_away
    hinge_z = lid.knob.base_top
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    # 1. Open the lid
    with step(r, 'open_lid') as s:
        # Pick the lid. Use a slightly higher z for the target to help IK for the reorient.
        open_target = place_at(lid.center, z=0.05)
        held_lid, why = pick_for(r, lid, open_target)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open to 60 degrees (pi/3 rad). 
        # This is usually enough to put the cube in and is more likely to be reachable than 90.
        open_angle = math.pi / 3
        why = reorient(r, held_lid, angle=open_angle, pivot=hinge_xyz)
        if why:
            # If 60 fails, try 45
            r.log('reorient_60_failed_trying_45')
            why = reorient(r, held_lid, angle=math.pi / 4, pivot=hinge_xyz)
            if why:
                return s.fail(why)
        
        let_go(r, held_lid)

    # 2. Put cube in chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # The open chest should be seen as a tray.
        chest = sc.find('tray')
        # The cube is a block. Since the open lid might also be seen as a block, 
        # we find the block nearest to the cube's original position.
        cube = sc.find('block', near=cube.center)
        
        if chest is None or cube is None:
            # Fallback: find any tray and any block
            chest = sc.find('tray')
            cube = sc.find('block')
            if chest is None or cube is None:
                return s.fail('perception')
        
        # Floor of the chest is 4mm.
        dest = place_in(chest, cube, floor=0.004)
            
        held_cube, why = pick_for(r, cube, dest)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest)
        if why:
            return s.fail(why)

    # 3. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the lid (knob) again. It might be seen as a 'lid' or 'block'.
        # It should be the part highest up and closest to the open knob's predicted position.
        # Predicted open knob center (approx): hinge_xy + rotation of (lid.center - hinge_xy)
        # For simplicity, look for the part nearest the original center but higher.
        lid_open = sc.find('lid', near=lid.center)
        if lid_open is None:
            lid_open = sc.find('block', near=lid.center)
        
        if lid_open is None:
            return s.fail('perception')
        
        # Target for closing. Use a slightly higher z for pick_for.
        close_target = place_at(lid_open.center, z=0.05)
        held_lid, why = pick_for(r, lid_open, close_target)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid shut back to 0 degrees.
        # reorient's angle is relative to the grasp's top-down pose.
        # Since we are now grasping the open lid, a pitch that moves it back to flat is needed.
        # Using angle=0 usually means returning it to the original orientation relative to the grasp.
        # To bring it from open to shut, we essentially reverse the opening motion.
        # If it was opened by +angle, we close it by moving to the original state.
        
        # Because the gripper is now at the open position, we need a target angle 
        # that brings the lid back to the table. 
        # Re-calculating based on the current state:
        why = reorient(r, held_lid, angle=0, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Final put to ensure it is fully seated and the arm folds away.
        final_place = place_at(lid.center, z=lid.knob.base_top)
        why = put(r, held_lid, final_place)
        if why:
            return s.fail(why)

    return None


