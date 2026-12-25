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

    # The chest is a rectangular box. The lid is on top.
    # The lid's center is the knob's center.
    # lid.width is the depth of the lid (front-to-back).
    # Chest front faces the base.
    lid_normal = lid.normal
    if np.dot(lid_normal, lid.center) < 0:
        lid_normal = -lid_normal
    
    # Knob is 1cm from the front edge. Hinge is at the back edge.
    # Distance from knob to hinge is approx lid_width - 1cm.
    hinge_dist = lid.width - 0.01
    hinge_xy = lid.center + (hinge_dist * lid_normal)
    # The hinge is at the top edge of the chest's back wall.
    hinge_z = lid.knob.base_top 
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    # 1. Open the lid
    with step(r, 'open_lid') as s:
        # Use a low target for pick_for to avoid 'unreachable' hover heights.
        # The target is for grasp planning; it doesn't need to be the final pose.
        open_target = place_at(lid.center, z=0.02)
        held_lid, why = pick_for(r, lid, open_target)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open. pi/2 (90 deg) is a safe open angle.
        # pivot=hinge_xyz forces the motion to be a rotation about the hinge.
        why = reorient(r, held_lid, angle=math.pi/2, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        let_go(r, held_lid)

    # 2. Put cube in chest
    with step(r, 'place_cube') as s:
        # See again now that the lid is open; the chest should be seen as a tray.
        sc = see(r)
        chest = sc.find('tray')
        # If chest isn't a tray, try to find the block that's not the cube.
        if chest is None:
            chest = sc.find('block', exclude=[sc.find('block', near=cube.center) if 'cube' in locals() else None])
            # If we still don't have it, look for any block that is NOT the cube.
            if chest is None:
                blocks = sc.all('block')
                for b in blocks:
                    if b.id != cube.id:
                        chest = b
                        break

        cube = sc.find('block')
        if chest is None or cube is None:
            return s.fail('perception')
        
        if chest.kind == 'tray':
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
        why = reorient(r, held_lid, angle=0, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Release to ensure it is flat.
        final_place = place_at(lid.center, z=lid.knob.base_top)
        why = put(r, held_lid, final_place)
        if why:
            return s.fail(why)

    return None
