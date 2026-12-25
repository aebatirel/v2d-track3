from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    1. Open the lid by picking the knob and reorienting it about the hinge.
    2. Pick the cube and place it inside the chest.
    3. Close the lid by picking the knob and reorienting it back to flat.
    """
    
    with step(r, 'perception_start') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')

    # Calculate hinge position
    # Chest front faces the base; the normal to the long axis (lid.normal) 
    # should be the front-to-back direction.
    # Ensure the normal points away from the base.
    lid_normal = lid.normal
    if np.dot(lid_normal, lid.center) < 0:
        lid_normal = -lid_normal
    
    # Distance from knob to hinge: chest depth (~6cm) - knob offset (1cm)
    hinge_dist = 0.055 
    hinge_xy = lid.center + (hinge_dist * lid_normal)
    hinge_z = lid.knob.base_top
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    # 1. Open the lid
    with step(r, 'open_lid') as s:
        # Pick the knob. place_at here acts as a target for pick_for's grasp planning.
        open_target = place_at(lid.center, z=lid.knob.top + 0.02)
        held_lid, why = pick_for(r, lid, open_target)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open to 90 degrees (pi/2) about the hinge.
        why = reorient(r, held_lid, angle=math.pi/2, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Release the knob so we can pick the cube.
        # Using let_go instead of put to avoid unnecessary movement back to a target.
        let_go(r, held_lid)

    # 2. Put cube in chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        chest = sc.find('tray')
        cube = sc.find('block')
        if chest is None or cube is None:
            return s.fail('perception')
        
        # Place inside the chest; chest floor is ~4mm.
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
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Pick the knob again.
        close_target = place_at(lid.center, z=lid.knob.top + 0.02)
        held_lid, why = pick_for(r, lid, close_target)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid shut (angle=0) about the hinge.
        why = reorient(r, held_lid, angle=0, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Final release to ensure it's seated.
        final_place = place_at(lid.center, z=lid.knob.base_top + 0.015)
        why = put(r, held_lid, final_place)
        if why:
            return s.fail(why)

    return None

