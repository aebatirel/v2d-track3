from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a chest lid via its knob, put a cube inside, and close the lid.
    
    Engineering Strategy:
    1. Perception: Identify the lid and the cube.
    2. Calculate Hinge Position: 
       - The lid is a 'lid' part. Its long axis is the width of the chest.
       - Its 'normal' (perpendicular to the long axis) is the depth axis.
       - The hinge is located at the back top edge of the lid.
    3. Open the Lid:
       - Pick the knob of the lid.
       - Use 'reorient' to swing the lid open. 
       - IMPORTANT: A negative angle in reorient (relative to the top-down grasp)
         swings the part's top (the knob) away from the robot base.
       - Pivot the rotation around the calculated hinge axis.
    4. Place Cube:
       - Pick the cube and place it in the chest (center of the lid's footprint).
       - Use a high hover to ensure we clear the open lid.
    5. Close the Lid:
       - Look again to find the open lid's knob.
       - Pick the knob and reorient it back to 0 degrees (flat) around the hinge.
    """

    # --- Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
            
        # The chest front faces the robot. 
        # lid.normal is the unit vector across the long side (width), i.e., the depth axis.
        # We ensure u_depth points from the front of the chest towards the back.
        u_depth = lid.normal if np.dot(lid.normal, radial(lid.center)) > 0 else -lid.normal
        
        # The lid's depth is lid.width (short side).
        # The knob is 1cm from the front edge.
        # Therefore, the distance from the knob center to the hinge (at the back edge) is:
        dist_knob_to_hinge = lid.width - 0.01
        p_hinge_xy = lid.knob.center + dist_knob_to_hinge * u_depth
        
        # The hinge axis is at the top of the lid plate.
        p_hinge_xyz = np.r_[p_hinge_xy, lid.knob.base_top]
        
        # Destination for the cube is the center of the chest.
        chest_interior_xy = lid.center

    # --- Open the Lid ---
    with step(r, 'open_lid') as s:
        # Grasp the knob.
        # We use a place_at to define the target for pick_for.
        place_for_pick = place_at(lid.knob.center, z=lid.knob.top, hover=0.06)
        
        held_lid, why = pick_for(r, lid, place_for_pick)
        if held_lid is None:
            return s.fail(why)
        
        # Swing the lid open.
        # Angle < 0 turns the top of the part (knob) away from the base.
        alpha_open = -np.radians(70) 
        why = reorient(r, held_lid, angle=alpha_open, pivot=p_hinge_xyz)
        if why:
            return s.fail(why)
            
        let_go(r, held_lid)

    # --- Put Cube inside Chest ---
    with step(r, 'place_cube') as s:
        # High hover to avoid colliding with the open lid.
        # z=0.004 reflects the chest's floor thickness.
        dest_cube = place_at(chest_interior_xy, z=0.004, hover=0.18)
            
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Close the Lid ---
    with step(r, 'close_lid') as s:
        # Look again to update the position of the open lid and its knob.
        sc_final = see(r)
        lid_open = sc_final.get(lid)
        if lid_open is None:
            lid_open = sc_final.find('lid')
            if lid_open is None:
                return s.fail('perception')
            
        # Pick the knob at its current elevated position.
        place_for_pick_open = place_at(lid_open.knob.center, z=lid_open.knob.top, hover=0.06)
        
        held_lid_close, why = pick_for(r, lid_open, place_for_pick_open)
        if held_lid_close is None:
            return s.fail(why)
        
        # Swing the lid back to 0 degrees (flat).
        # Since the grasp is still top-down, target angle 0 is the shut position.
        why = reorient(r, held_lid_close, angle=0.0, pivot=p_hinge_xyz)
        if why:
            return s.fail(why)
            
        let_go(r, held_lid_close)

    return None

