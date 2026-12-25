from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    
    Strategy:
    1. Perceive the lid and the cube.
    2. Identify the hinge position at the back edge of the lid using the lid's normal.
    3. Open the lid by grasping the knob and swinging it back (away from the arm) using reorient.
    4. Perceive the chest interior (should be a 'tray') and the cube.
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
    # lid.length is the long side (chest width), lid.width is the short side (chest depth).
    # lid.normal is the unit vector along the short side.
    # The knob (lid.center) is 1 cm from the front edge.
    # The hinge is at the back edge.
    
    # Determine direction from knob to hinge (must be pointing away from the base).
    norm_val = np.linalg.norm(lid.center)
    direction = lid.normal if np.dot(lid.normal, lid.center) > 0 else -lid.normal
    
    dist_knob_to_hinge = lid.width - 0.01
    hinge_xy = lid.center + dist_knob_to_hinge * direction
    # The hinge axis height is the top of the chest walls (the lid's plate top).
    hinge_z = lid.knob.base_top 
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # The chest is very close to the base (12-13 cm). 
        # High hover heights in place_at often cause 'unreachable' failures for the SO-101.
        # We use a minimal hover to keep the pick_for constraint loose.
        open_place = place_at(lid.center, z=lid.top, hover=lid.top + 0.01)
        
        held_lid, why = pick_for(r, lid, open_place)
        if held_lid is None:
            return s.fail(why)
        
        # Open the lid by swinging the knob away from the base.
        # reorient angle: positive turns top towards base, negative turns it away.
        # 90 degrees back = -pi/2.
        open_angle = -math.pi / 2 
        why = reorient(r, held_lid, angle=open_angle, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        let_go(r, held_lid)

    # 3. Put cube in chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Chest interior should be seen as a 'tray'.
        chest = sc.find('tray')
        cube_now = sc.find('block', near=cube.center)
        
        if chest is None or cube_now is None:
            # Fallback search
            chest = sc.find('tray')
            cube_now = sc.find('block')
            if chest is None or cube_now is None:
                return s.fail('perception')
        
        # Chest walls/floor are 4mm thick.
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
        # Look for the lid again; it might be seen as 'lid' or 'block' while open.
        lid_open = sc.find('lid', near=lid.center)
        if lid_open is None:
            lid_open = sc.find('block', near=lid.center)
        
        if lid_open is None:
            return s.fail('perception')
        
        # Use a low hover again to ensure reachability.
        close_place = place_at(lid_open.center, z=lid_open.top, hover=lid_open.top + 0.01)
        held_lid_close, why = pick_for(r, lid_open, close_place)
        if held_lid_close is None:
            return s.fail(why)
        
        # Rotate the lid back down to flat (angle 0).
        why = reorient(r, held_lid_close, angle=0, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Final set down to ensure the arm folds away.
        final_place = place_at(lid_open.center, z=lid_open.top, hover=lid_open.top + 0.01)
        why = put(r, held_lid_close, final_place)
        if why:
            return s.fail(why)

    return None
