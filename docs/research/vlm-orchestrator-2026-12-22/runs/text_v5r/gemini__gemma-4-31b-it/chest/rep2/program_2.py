from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a chest lid via its knob, put a cube inside, and close the lid.
    
    Engineering choices:
    1. The chest itself is often not detected as a separate 'tray' or 'block' 
       because the lid is shut on top of it. We use the lid's center as the 
       chest's center for the cube placement.
    2. The chest's depth is its smaller dimension (6cm) compared to its width (9cm).
       Therefore, the lid's long axis ('axis') is the width, and the 'normal' 
       is the depth axis.
    3. We calculate the hinge position along the lid's normal, moving from 
       the knob towards the back of the chest (away from the arm's base).
    4. We use a target open position that is approximately 10 degrees past 
       vertical (100 degrees total swing) to ensure it is fully open.
    """
    
    # --- Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
            
        # Save original knob position for closing the lid later
        knob_pos = lid.knob.center
        knob_top = lid.knob.top
        chest_center = lid.center

    # --- Open the Lid ---
    with step(r, 'open_lid') as s:
        # The chest's depth axis is lid.normal.
        # The chest front faces the base, so the hinge (back) is in the 
        # direction of the radial vector from the base.
        dist_vec = radial(lid.center)
        dir_to_hinge = lid.normal if np.dot(lid.normal, dist_vec) > 0 else -lid.normal
        
        # L = knob-to-hinge distance. 
        # Depth is ~6cm, knob is ~1cm from front, so L is ~5cm.
        L = 0.055 
        p_hinge_xy = np.array(knob_pos) + dir_to_hinge * L
        
        # Open position: swing knob to ~100 degrees (10 deg past vertical).
        # xy_open = hinge_xy + dir_to_hinge * L * sin(10 deg)
        # z_open = knob_top + L * cos(10 deg)
        xy_open = p_hinge_xy + dir_to_hinge * (L * 0.17)
        z_open = knob_top + (L * 0.98)
        
        place_open = place_at(xy_open, z=z_open, hover=0.12)
        
        # Pick for the open position to ensure reachability.
        held, why = pick_for(r, lid, place_open)
        if held is None:
            return s.fail(why)
        
        # Moving to place_open will swing the hinged lid open.
        why = put(r, held, place_open)
        if why:
            return s.fail(why)

    # --- Put Cube inside Chest ---
    with step(r, 'place_cube') as s:
        # The chest isn't usually detected as a Part, so we use place_at
        # at the center of the lid (which is the center of the chest).
        # Floor of the chest is 4mm above table.
        dest = place_at(chest_center, z=0.004, hover=0.1)
            
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # --- Close the Lid ---
    with step(r, 'close_lid') as s:
        # We need to return the knob to its original shut position.
        place_shut = place_at(knob_pos, z=knob_top, hover=0.12)
        
        # Refresh look to find the lid in its current open position.
        sc = see(r)
        lid_open = sc.get(lid)
        if lid_open is None:
            return s.fail('perception')
            
        held, why = pick_for(r, lid_open, place_shut)
        if held is None:
            return s.fail(why)
            
        # Putting the knob back at the shut position swings the lid closed.
        why = put(r, held, place_shut)
        if why:
            return s.fail(why)

    return None
