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
    # lid.width is the depth of the lid (short axis).
    # The chest front faces the arm, so the hinge (back edge) is further from the base.
    # lid.normal is the short axis unit vector.
    axis_to_hinge = lid.normal if np.dot(lid.normal, lid.center) > 0 else -lid.normal
    
    # The knob is 1 cm from the front edge. The total depth is lid.width.
    dist_knob_to_hinge = lid.width - 0.01
    hinge_xy = lid.center + dist_knob_to_hinge * axis_to_hinge
    # The hinge is at the plate's top level.
    hinge_z = lid.knob.base_top
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    # 1. Open the lid
    with step(r, 'open_lid') as s:
        # Using a Place with a low hover height to avoid 'unreachable' failures.
        # The SO-101 has a limited reach; high hover can push the TCP out of range.
        pick_target = place_at(lid.center, z=lid.top, hover=lid.top + 0.02)
        held_lid, why = pick_for(r, lid, pick_target)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open. 
        # To swing the lid 'up and back', the knob (at the front) must move 
        # in an arc away from the base. reorient angle < 0 tilts top away from base.
        # ~60 degrees (-pi/3) is generally sufficient to clear the cube.
        open_angle = -math.pi / 3 
        why = reorient(r, held_lid, angle=open_angle, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        let_go(r, held_lid)

    # 2. Put cube in chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Once the lid is open, the chest interior should be detected as a 'tray'.
        chest = sc.find('tray')
        # Use the initial cube position to disambiguate if the lid is now seen as a block.
        cube_now = sc.find('block', near=cube.center)
        
        if chest is None or cube_now is None:
            # Fallback if near search fails or tray not seen
            chest = sc.find('tray')
            cube_now = sc.find('block')
            if chest is None or cube_now is None:
                return s.fail('perception')
        
        # Chest floor is 4mm thick.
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
        # The open lid might be seen as 'lid' or 'block'.
        lid_open = sc.find('lid', near=lid.center)
        if lid_open is None:
            lid_open = sc.find('block', near=lid.center)
        
        if lid_open is None:
            return s.fail('perception')
        
        # We target the original shut position.
        # Again, using a conservative hover to avoid reachability issues.
        final_place = place_at(lid.center, z=lid.top, hover=lid.top + 0.02)
        held_lid_close, why = pick_for(r, lid_open, final_place)
        if held_lid_close is None:
            return s.fail(why)
        
        # Rotate the lid back down to the flat position.
        # With the hinge as pivot and a top-down grasp, angle=0 (vertical TCP)
        # forces the lid to be flat.
        why = reorient(r, held_lid_close, angle=0, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Final put to ensure the lid is seated and the arm is folded.
        why = put(r, held_lid_close, final_place)
        if why:
            return s.fail(why)

    return None
