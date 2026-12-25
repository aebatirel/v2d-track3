from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a chest lid via its knob, put a cube inside, and close the lid.
    
    Engineering choices:
    1. Use the knob's position as the reference for the lid's location.
    2. Calculate the lid's rotation based on the hinge being at the back of the chest.
    3. To avoid reachability issues, open the lid to a moderate angle (approx 70 deg)
       rather than fully open, which is sufficient to place the cube.
    4. The chest center is estimated by offsetting from the knob position along the depth axis.
    """
    
    # --- Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
            
        # For a 'lid' part, the 'center' is the knob's center.
        knob_pos = lid.center
        knob_top = lid.top
        
        # Identify the axis pointing from the front to the back of the chest.
        # The chest front faces the robot base.
        dir_away = radial(knob_pos)
        # lid.normal is the depth axis (short side of the rectangle).
        dir_depth = lid.normal * np.sign(np.dot(lid.normal, dir_away))
        
        # Save original state for closing.
        start_knob_pos = np.array(knob_pos)
        start_knob_top = knob_top

    # --- Open the Lid ---
    with step(r, 'open_lid') as s:
        # L is the distance from the knob to the hinge.
        # Chest depth is ~6cm, knob is ~1cm from front, so L is ~5cm.
        L = 0.05 
        theta = np.radians(70)
        
        # Rotation formula: P(theta) = P_hinge + L*cos(theta)*u_towards_arm + L*sin(theta)*z
        # P_hinge = P_knob(0) + L * dir_depth
        # u_towards_arm = -dir_depth
        # P_knob(theta) = (P_knob(0) + L*dir_depth) - L*cos(theta)*dir_depth + L*sin(theta)*z
        # P_knob(theta) = P_knob(0) + L * (1 - cos(theta)) * dir_depth + L * sin(theta) * z
        
        xy_open = start_knob_pos + L * (1 - np.cos(theta)) * dir_depth
        z_open = start_knob_top + L * np.sin(theta)
        
        # Use a lower hover to avoid kinematics limits.
        place_open = place_at(xy_open, z=z_open, hover=0.12)
        
        held, why = pick_for(r, lid, place_open)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, place_open)
        if why:
            return s.fail(why)

    # --- Put Cube inside Chest ---
    with step(r, 'place_cube') as s:
        # The chest center is approx 3cm from front. Knob is 1cm from front.
        # Offset from knob to center is ~2cm along dir_depth.
        chest_center = start_knob_pos + 0.02 * dir_depth
        
        # Floor is ~4mm thick.
        dest = place_at(chest_center, z=0.004, hover=0.1)
            
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # --- Close the Lid ---
    with step(r, 'close_lid') as s:
        # Return the knob to its original shut position.
        place_shut = place_at(start_knob_pos, z=start_knob_top, hover=0.12)
        
        # Refresh look to find the lid in its current open position.
        sc = see(r)
        lid_open = sc.get(lid)
        if lid_open is None:
            return s.fail('perception')
            
        held, why = pick_for(r, lid_open, place_shut)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, place_shut)
        if why:
            return s.fail(why)

    return None

