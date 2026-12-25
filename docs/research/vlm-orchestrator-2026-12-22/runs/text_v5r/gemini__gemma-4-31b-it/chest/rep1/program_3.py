from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    
    Strategy:
    1. Perceive the lid and the cube.
    2. Open the lid by grasping the knob and rotating it around the hinge.
    3. Perceive the open chest (likely a tray) and the cube.
    4. Pick the cube and place it inside the chest.
    5. Close the lid by grasping the knob and rotating it back to 0 degrees.
    """
    
    with step(r, 'perception_initial') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')

    # The chest front faces the arm's base.
    # The knob (lid.center) is 1cm from the front edge.
    # The hinge is at the back edge.
    # Chest depth is approx 6cm. Lid depth is approx 6.6cm.
    # Distance from knob to hinge is approx (6.6 - 1) = 5.6 cm.
    # The vector from the base (0,0) to the lid.center is the approximate front-to-back axis.
    lid_center_xy = lid.center
    norm_dist = np.linalg.norm(lid_center_xy)
    if norm_dist < 1e-4:
        return s.fail('perception')
    
    axis_front_to_back = lid_center_xy / norm_dist
    
    # Estimate hinge position: distance from knob to hinge
    # Chest depth is 5.8-6.6cm, lid is 3mm larger on each side.
    # Distance = depth + 0.006 - 0.01 approx 0.058m.
    hinge_dist = 0.058 
    hinge_xy = lid_center_xy + hinge_dist * axis_front_to_back
    hinge_z = lid.knob.base_top
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    # 1. Open the lid
    with step(r, 'open_lid') as s:
        # Use a target for pick_for to plan the grasp. 
        # The lid center is well within the reachable workspace (12-25cm).
        open_target = place_at(lid_center_xy, z=0.02)
        held_lid, why = pick_for(r, lid, open_target)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open to ~90 degrees about the hinge.
        # reorient angle=pi/2 pivots the part about the specified point.
        why = reorient(r, held_lid, angle=math.pi/2, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Let go of the knob while the lid is held open.
        let_go(r, held_lid)

    # 2. Put cube in chest
    with step(r, 'place_cube') as s:
        # See again to find the chest (now open) and the cube.
        sc = see(r)
        # The open chest should now be seen as a tray.
        chest = sc.find('tray')
        
        # If chest is not seen as a tray, try to find a block that isn't the cube.
        if chest is None:
            blocks = sc.all('block')
            for b in blocks:
                # Identify the cube by looking for the smallest block or using the id
                # if it's still tracked.
                if b.id != cube.id:
                    chest = b
                    break
        
        cube = sc.find('block')
        if chest is None or cube is None:
            return s.fail('perception')
        
        if chest.kind == 'tray':
            # Use place_in for trays. Floor is 4mm.
            dest = place_in(chest, cube, floor=0.004)
        else:
            # Fallback to place_at if chest is seen as a block.
            dest = place_at(chest.center, z=0.004)
            
        held_cube, why = pick_for(r, cube, dest)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest)
        if why:
            return s.fail(why)

    # 3. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Pick the knob again.
        close_target = place_at(lid.center, z=0.02)
        held_lid, why = pick_for(r, lid, close_target)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid shut (angle=0) about the hinge.
        # Since we picked the lid while it was open, 0 is the original position.
        # However, reorient angle is relative to the grasp's top-down pose.
        # To return it to flat, we need to rotate it back.
        # Given it was opened to pi/2, we rotate by -pi/2.
        why = reorient(r, held_lid, angle=-math.pi/2, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Release and move arm away.
        final_place = place_at(lid.center, z=lid.knob.base_top)
        why = put(r, held_lid, final_place)
        if why:
            return s.fail(why)

    return None

