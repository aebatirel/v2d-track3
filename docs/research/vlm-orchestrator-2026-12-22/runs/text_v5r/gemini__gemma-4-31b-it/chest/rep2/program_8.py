from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a chest lid via its knob, put a cube inside, and close the lid.
    
    Engineering Strategy:
    1. Perceive the lid and the cube.
    2. Identify the hinge: It is the back top edge of the chest.
       The lid's knob is 1 cm from the front edge.
       The chest's depth is the lid's shorter dimension (lid.width).
    3. Open the lid: 
       - Use a negative angle in reorient to swing the lid up and back (away from the robot).
       - Constrain the grasp by picking for the open position.
    4. Place the cube: 
       - Target the interior center of the chest.
    5. Close the lid: 
       - Reorient back to angle 0.
    """

    # --- Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
            
        # The chest front faces the robot. The axis from front to back is approx radial.
        u_depth = radial(lid.center)
        
        # Lid dimensions: length is the long side (width of chest), 
        # width is the short side (depth of chest).
        depth = lid.width
        
        # Knob is 1 cm from the front edge. Hinge is at the back edge.
        dist_knob_to_hinge = depth - 0.01
        # The lid's surface height is lid.knob.base_top.
        p_hinge = np.r_[lid.center + dist_knob_to_hinge * u_depth, lid.knob.base_top]
        
        # Calculate the knob position when open (alpha = 70 degrees).
        alpha = np.radians(70)
        v_shut = lid.center - p_hinge[:2] # Vector from hinge to knob (xy)
        # v_open = v_shut * cos(alpha) + (z_axis * sin(alpha)) in 3D
        p_knob_open = np.r_[p_hinge[:2] + v_shut * np.cos(alpha), 
                            p_hinge[2] + np.sin(alpha) * dist_knob_to_hinge]
        
        # Target interior center for the cube.
        # Interior center is approx lid.center + (depth/2 - 0.01) * u_depth.
        chest_interior_xy = lid.center + (depth / 2.0 - 0.01) * u_depth

    # --- Open the Lid ---
    with step(r, 'open_lid') as s:
        # Constraint place for picking the lid so the arm can reach the open pose.
        place_open = place_at(
            p_knob_open[:2], 
            z=p_knob_open[2], 
            hover=p_knob_open[2] + 0.05, 
            orient=('axis', np.arctan2(u_depth[1], u_depth[0]))
        )
        
        held_lid, why = pick_for(r, lid, place_open)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid up and back. Negative angle moves the knob away from the base.
        why = reorient(r, held_lid, angle=-alpha, pivot=p_hinge)
        if why:
            return s.fail(why)
            
        let_go(r, held_lid)

    # --- Put Cube inside Chest ---
    with step(r, 'place_cube') as s:
        # High hover to clear the open lid.
        dest_cube = place_at(chest_interior_xy, z=0.004, hover=0.15)
            
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Close the Lid ---
    with step(r, 'close_lid') as s:
        # Refresh look to find the lid in its open position.
        sc_final = see(r)
        lid_open = sc_final.get(lid)
        if lid_open is None:
            lid_open = sc_final.find('lid')
            if lid_open is None:
                return s.fail('perception')
            
        # Constraint place for closing the lid.
        place_shut = place_at(
            lid.center, 
            z=lid.knob.base_top + 0.01, 
            hover=0.1, 
            orient=('axis', np.arctan2(u_depth[1], u_depth[0]))
        )
        
        held_lid_close, why = pick_for(r, lid_open, place_shut)
        if held_lid_close is None:
            return s.fail(why)
        
        # Rotate back to 0 degrees.
        why = reorient(r, held_lid_close, angle=0, pivot=p_hinge)
        if why:
            return s.fail(why)
            
        let_go(r, held_lid_close)

    return None
