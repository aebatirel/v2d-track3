from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    
    Strategy:
    1. Perceive the lid and the cube.
    2. Open the lid by grasping the knob and rotating it about the hinge.
       We use reorient with a negative angle to swing the knob up and away from the base.
    3. Perceive the open chest (as a tray) and the cube.
    4. Pick the cube and place it inside the chest.
    5. Close the lid by grasping the knob and rotating it back down.
    """
    
    with step(r, 'perception_initial') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')

    # Lid properties and hinge calculation
    # lid.center is the knob center. 
    # The lid is hinged along the back top edge of the chest.
    # Lid length is roughly 9cm, knob is 1cm from the front edge.
    # distance from knob to hinge is roughly length - 0.01m.
    # axis_away points from the base towards the back of the chest.
    axis_away = lid.axis if np.dot(lid.axis, lid.center) > 0 else -lid.axis
    hinge_dist = lid.length - 0.01
    hinge_xy = lid.center + hinge_dist * axis_away
    hinge_z = lid.knob.base_top
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    # 1. Open the lid
    with step(r, 'open_lid') as s:
        # We use a target slightly shifted away from the base to avoid the 
        # arm's close-range reachability limit (the 'dead zone').
        open_target = place_at(lid.center + 0.02 * axis_away, z=0)
        held_lid, why = pick_for(r, lid, open_target)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open. angle < 0 moves the top (knob) away from the base.
        open_angle = -math.pi / 3 # 60 degrees
        why = reorient(r, held_lid, angle=open_angle, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        let_go(r, held_lid)

    # 2. Put cube in chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # After opening, the chest should be seen as a tray.
        chest = sc.find('tray')
        # Identify the cube. Use the original center to disambiguate if the open lid is seen as a block.
        cube_now = sc.find('block', near=cube.center)
        
        if chest is None or cube_now is None:
            # Fallback
            chest = sc.find('tray')
            cube_now = sc.find('block')
            if chest is None or cube_now is None:
                return s.fail('perception')
        
        # Chest floor is 4mm.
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
        # Find the open lid knob.
        lid_open = sc.find('lid', near=lid.center)
        if lid_open is None:
            lid_open = sc.find('block', near=lid.center)
        
        if lid_open is None:
            return s.fail('perception')
        
        # Use a target shifted away to ensure reachability.
        close_target = place_at(lid_open.center + 0.02 * axis_away, z=0)
        held_lid, why = pick_for(r, lid_open, close_target)
        if held_lid is None:
            return s.fail(why)
        
        # Since we pick the open lid (tilted), and the target shut pose 
        # involves moving the knob towards the base, we use a positive angle.
        # The angle should be enough to bring the lid back to flat.
        close_angle = math.pi / 3
        why = reorient(r, held_lid, angle=close_angle, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Ensure the lid is fully seated.
        final_place = place_at(lid.center, z=lid.knob.base_top)
        why = put(r, held_lid, final_place)
        if why:
            return s.fail(why)

    return None
