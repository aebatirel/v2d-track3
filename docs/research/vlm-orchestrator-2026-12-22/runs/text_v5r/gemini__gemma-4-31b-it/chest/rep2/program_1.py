from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open chest lid via knob, put cube inside, close lid.
    """
    # --- Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        # The chest is a rectangular box. Depending on its height/shape, 
        # it may be seen as a 'tray' or a 'block'.
        chest = sc.find('tray')
        if chest is None:
            # If not a tray, look for another block that isn't the cube.
            chest = sc.find('block', exclude=[cube])
            
        if lid is None or cube is None or chest is None:
            return s.fail('perception')
            
        # Knob parameters
        knob_pos = lid.knob.center
        knob_z = lid.knob.top
        
        # The chest's front faces the base. lid.axis is the long axis (depth).
        # Based on chest depth (~6cm), knob dist from front (~1cm), 
        # and overhang (~3mm), the distance from knob to hinge is approx 5-6cm.
        # Let's calculate a safe open position for the knob.
        # R is distance from knob to hinge.
        R = 0.055 
        # Hinge is at the back, so along the long axis of the lid.
        p_hinge = np.array(knob_pos) + lid.axis * R
        # Open position: knob moves in an arc to be approximately above the hinge.
        p_open = p_hinge + np.array([0, 0, R])
        
    # --- Open the Lid ---
    with step(r, 'open_lid') as s:
        # We want a grasp that is reachable at both the shut and open positions.
        # Use place_at for the target open position to guide pick_for.
        place_open = place_at(p_open[:2], z=p_open[2], hover=0.1)
        
        held, why = pick_for(r, lid, place_open)
        if held is None:
            return s.fail(why)
        
        # put() will lift the part (causing the lid to swing open)
        # and then move it to the target position.
        why = put(r, held, place_open)
        if why:
            return s.fail(why)

    # --- Put Cube inside Chest ---
    with step(r, 'place_cube') as s:
        # Chest is used as the container. 
        # If it's a 'tray', place_in works. If it's a 'block', we use place_at.
        if chest.kind == 'tray':
            dest = place_in(chest, cube, floor=0.004)
        else:
            # Manual placement for a 'block' chest.
            # Cube's reference point (underside) goes to 4mm above table.
            dest = place_at(chest.center, z=0.004, hover=0.1)
            
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # --- Close the Lid ---
    with step(r, 'close_lid') as s:
        # We need to pick the knob and move it back to the shut position.
        # The shut position is the original knob position.
        place_shut = place_at(knob_pos, z=knob_z, hover=0.1)
        
        # Refresh look to find the lid in its current open position.
        sc = see(r)
        lid_open = sc.get(lid)
        if lid_open is None:
            return s.fail('perception')
            
        held, why = pick_for(r, lid_open, place_shut)
        if held is None:
            return s.fail(why)
            
        # Putting the knob back at its original position will swing the lid shut.
        why = put(r, held, place_shut)
        if why:
            return s.fail(why)

    return None

