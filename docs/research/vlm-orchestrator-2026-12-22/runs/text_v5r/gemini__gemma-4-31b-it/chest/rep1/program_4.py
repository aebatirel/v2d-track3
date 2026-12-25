from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    
    Strategy:
    1. Perceive the lid and the cube.
    2. Open the lid by grasping the knob and rotating it about the hinge using reorient.
    3. Perceive the open chest (as a tray) and the cube.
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
    # Chest depth is approx 6cm, lid length is approx 9cm.
    # The lid's long axis (lid.axis) is the front-to-back direction.
    # The hinge is at the back edge of the chest, which is (lid.length - 0.003) 
    # from the front edge of the lid.
    # The distance from the knob (lid.center) to the hinge is:
    # (lid.length - 0.003) - 0.01 = lid.length - 0.013.
    
    # Ensure the axis points away from the arm's base.
    axis_away = lid.axis if np.dot(lid.axis, lid.center) > 0 else -lid.axis
    hinge_dist = lid.length - 0.013
    hinge_xy = lid.center + hinge_dist * axis_away
    hinge_z = lid.knob.base_top
    hinge_xyz = np.r_[hinge_xy, hinge_z]

    # 1. Open the lid
    with step(r, 'open_lid') as s:
        # Use a simple place_at for the pick target.
        open_target = place_at(lid.center, z=0.02)
        held_lid, why = pick_for(r, lid, open_target)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open. To rotate the lid 90 degrees about the hinge, 
        # the hand (holding the knob) must rotate from vertical to horizontal 
        # pointing away from the base (angle = pi/2).
        # The TCP moves in an arc centered at the hinge.
        why = reorient(r, held_lid, angle=math.pi/2, pivot=hinge_xyz)
        if why:
            # Fallback: try a smaller angle or just move the TCP in an arc
            r.log('reorient_failed_trying_smaller')
            why = reorient(r, held_lid, angle=math.pi/4, pivot=hinge_xyz)
            if why:
                return s.fail(why)
        
        # Let go of the knob while the lid is held open.
        let_go(r, held_lid)

    # 2. Put cube in chest
    with step(r, 'place_cube') as s:
        sc = see(r)
        # The open chest should now be seen as a tray.
        chest = sc.find('tray')
        
        # Identify the cube (it should be the only 'block' left if the lid is not a block).
        cube = sc.find('block')
        
        if chest is None or cube is None:
            # If the chest is seen as a block, try to find the one that isn't the cube.
            blocks = sc.all('block')
            if len(blocks) >= 2:
                for b in blocks:
                    if b.id != cube.id:
                        chest = b
                        break
            else:
                return s.fail('perception')
        
        if chest.kind == 'tray':
            # Floor is 4mm.
            dest = place_in(chest, cube, floor=0.004)
        else:
            # Fallback for block-kind chest.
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
        
        # The knob is now higher and shifted. Use the latest look.
        close_target = place_at(lid.center, z=0.02)
        held_lid, why = pick_for(r, lid, close_target)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid shut (angle=0 = vertical relative to the lid's original state).
        # Since we held it at pi/2, angle=0 brings the hand (and lid) back to flat.
        why = reorient(r, held_lid, angle=0, pivot=hinge_xyz)
        if why:
            return s.fail(why)
        
        # Release the knob and fold away.
        # final_place is where the knob rests when shut.
        final_place = place_at(lid.center, z=lid.knob.base_top)
        why = put(r, held_lid, final_place)
        if why:
            return s.fail(why)

    return None

