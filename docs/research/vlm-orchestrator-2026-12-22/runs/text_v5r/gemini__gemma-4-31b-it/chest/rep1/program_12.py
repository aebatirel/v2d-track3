from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    
    Strategy:
    1. Perceive the lid and the cube.
    2. Calculate the hinge position (back edge of the lid).
    3. Open the lid by grasping the knob and swinging it back using reorient.
    4. Perceive the open chest interior (which should be seen as a 'tray').
    5. Pick the cube and place it inside the chest using place_in.
    6. Close the lid by grasping the knob and swinging it back down to 0.
    """
    
    # 1. Initial Perception
    with step(r, 'perception_initial') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')

    # The chest front faces the arm, and it's a small box.
    # lid.width is the depth (short dimension), lid.length is the width.
    # The hinge is at the back edge, furthest from the base.
    # Use the normalized center vector as the axis from front to back.
    norm_center = np.linalg.norm(lid.center)
    if norm_center < 1e-3:
        # Fallback if lid is at the base origin (unlikely)
        axis_to_hinge = np.array([1.0, 0.0])
    else:
        axis_to_hinge = lid.center / norm_center
    
    # Hinge is at the back edge of the lid.
    hinge_xy = lid.center + (lid.width / 2.0) * axis_to_hinge
    # The hinge axis is at the top of the chest walls.
    hinge_z = lid.knob.base_top 
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # To avoid 'unreachable' during pick_for's carry check, we use a very low hover height.
        # The robot struggles with poses that are both close to the base and high.
        # Since we only need to lift and rotate, a small hover is sufficient.
        open_place = place_at(lid.center, z=lid.top, hover=lid.top + 0.02)
        
        held_lid, why = pick_for(r, lid, open_place)
        if held_lid is None:
            return s.fail(why)
        
        # swing the lid open. 
        # angle > 0 turns the part's top towards the base.
        # Since hinge is at the back, this lifts the front.
        open_angle = math.pi / 2  # 90 degrees
        why = reorient(r, held_lid, angle=open_angle, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Release while open.
        let_go(r, held_lid)

    # 3. Put cube in chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Chest interior should now be seen as a 'tray'.
        chest = sc.find('tray')
        # Find the cube.
        cube_now = sc.find('block', near=cube.center)
        
        if chest is None or cube_now is None:
            # Fallback search
            chest = sc.find('tray')
            cube_now = sc.find('block')
            if chest is None or cube_now is None:
                return s.fail('perception')
        
        # Task says chest walls/floor are 4mm thick.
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
        # Open lid might be seen as 'lid' or 'block'.
        lid_open = sc.find('lid', near=lid.center)
        if lid_open is None:
            lid_open = sc.find('block', near=lid.center)
        
        if lid_open is None:
            return s.fail('perception')
        
        # Target the shut position. Use low hover height again.
        close_place = place_at(lid.center, z=lid.top, hover=lid.top + 0.02)
        held_lid_close, why = pick_for(r, lid_open, close_place)
        if held_lid_close is None:
            return s.fail(why)
        
        # Rotate the lid back down to flat (angle 0).
        why = reorient(r, held_lid_close, angle=0, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Put it down and fold arm away.
        why = put(r, held_lid_close, close_place)
        if why:
            return s.fail(why)

    return None
