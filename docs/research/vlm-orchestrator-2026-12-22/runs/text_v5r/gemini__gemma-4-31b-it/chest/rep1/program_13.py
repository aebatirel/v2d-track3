from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    
    Strategy:
    1. Perceive the lid and the cube.
    2. Calculate the hinge position (back edge of the lid).
    3. Open the lid by grasping the knob and swinging it back (away from the arm).
    4. Perceive the open chest interior (which should be seen as a 'tray').
    5. Pick the cube and place it inside the chest.
    6. Close the lid by grasping the knob and swinging it back down.
    """
    
    # 1. Initial Perception
    with step(r, 'perception_initial') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')

    # The chest front faces the arm. 
    # The lid is a flat plate with a knob. lid.center is the knob centre.
    # lid.width (short side) is the depth (front-to-back).
    # The knob is 1 cm from the lid's front edge.
    # The hinge is at the back edge.
    dist_knob_to_hinge = lid.width - 0.01
    
    # Unit vector from the arm's base towards the chest.
    norm_center = np.linalg.norm(lid.center)
    axis_to_hinge = lid.center / norm_center if norm_center > 1e-3 else np.array([1.0, 0.0])
    
    # Hinge is at the back edge of the lid.
    hinge_xy = lid.center + dist_knob_to_hinge * axis_to_hinge
    # The hinge axis height is the top of the chest walls.
    hinge_z = lid.knob.base_top 
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # We use a simple place_at for the pick to avoid over-constraining the grasp.
        # The lid is thin; we just need a reachable grasp.
        open_place = place_at(lid.center, z=lid.top, hover=lid.top + 0.05)
        
        held_lid, why = pick_for(r, lid, open_place)
        if held_lid is None:
            return s.fail(why)
        
        # Open the lid by swinging the knob away from the base.
        # reorient angle: pi/2 turns the part's top towards the base.
        # To swing the knob (the top) away from the base, we use negative angle.
        open_angle = -math.pi / 2  # 90 degrees back
        why = reorient(r, held_lid, angle=open_angle, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Release the lid while it is open.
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
        
        # Walls/floor are 4mm thick.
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
        
        # Grasp the knob again.
        close_place = place_at(lid_open.center, z=lid_open.top, hover=lid_open.top + 0.05)
        held_lid_close, why = pick_for(r, lid_open, close_place)
        if held_lid_close is None:
            return s.fail(why)
        
        # Rotate the lid back down to flat (angle 0).
        why = reorient(r, held_lid_close, angle=0, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Use put to ensure the arm folds away.
        # Using a very low hover to avoid colliding with the chest walls.
        final_place = place_at(lid.center, z=lid.top, hover=lid.top + 0.02)
        why = put(r, held_lid_close, final_place)
        if why:
            return s.fail(why)

    return None

