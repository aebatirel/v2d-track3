from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Open a chest lid via its knob, put a cube inside, and close the lid.
    
    Engineering Strategy:
    1. Identify the lid and the cube.
    2. Calculate the hinge position: The lid is hinged at the back edge.
       The knob is 1 cm from the front edge.
    3. Open the lid: Pick the knob and use reorient to swing the lid up and back.
       To avoid reachability issues (the chest is close to the robot's inner limit),
       we use a pick_for target slightly offset from the knob.
    4. Put the cube: Pick the cube and place it inside the chest center.
    5. Close the lid: Re-identify the open lid, pick the knob, and swing it back to flat.
    """

    # --- Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
            
        # The chest front faces the robot. radial(lid.center) is the front-to-back axis.
        u_depth = radial(lid.center)
        
        # Lid depth is lid.width (short side).
        # Knob is 1cm from front edge. Hinge is at the back edge.
        # Distance from knob to hinge = (lid.width - 0.01)
        dist_knob_to_hinge = lid.width - 0.01
        p_hinge_xy = lid.knob.center + dist_knob_to_hinge * u_depth
        p_hinge_xyz = np.r_[p_hinge_xy, lid.knob.base_top]
        
        # Chest interior target for the cube.
        chest_interior_xy = lid.center

    # --- Open the Lid ---
    with step(r, 'open_lid') as s:
        # To prevent 'later_unreachable' errors caused by the chest being close to the base,
        # we provide a pick_for 'place' that is slightly further away from the robot.
        # This encourages a grasp that is more reachable for the required movements.
        pick_target_xy = lid.knob.center + 0.03 * u_depth
        place_for_pick = place_at(pick_target_xy, z=lid.knob.base_top, hover=0.06)
        
        held_lid, why = pick_for(r, lid, place_for_pick)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid up and back (away from the robot).
        # angle > 0 turns top towards base; angle < 0 turns top away.
        alpha_open = -np.radians(80)
        why = reorient(r, held_lid, angle=alpha_open, pivot=p_hinge_xyz)
        if why:
            return s.fail(why)
            
        let_go(r, held_lid)

    # --- Put Cube inside Chest ---
    with step(r, 'place_cube') as s:
        # Use a high hover to clear the open lid.
        dest_cube = place_at(chest_interior_xy, z=0.004, hover=0.15)
            
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Close the Lid ---
    with step(r, 'close_lid') as s:
        # Look again to find the lid in its open position.
        sc_final = see(r)
        lid_open = sc_final.get(lid)
        if lid_open is None:
            lid_open = sc_final.find('lid')
            if lid_open is None:
                return s.fail('perception')
            
        # Pick the lid at its current open position.
        # Again, use a target offset from the knob to ensure reachability.
        pick_target_open_xy = lid_open.knob.center + 0.03 * u_depth
        place_for_pick_open = place_at(pick_target_open_xy, z=lid_open.knob.top, hover=0.06)
        
        held_lid_close, why = pick_for(r, lid_open, place_for_pick_open)
        if held_lid_close is None:
            return s.fail(why)
        
        # Rotate back to 0 degrees (flat).
        # Since we pick from above and opened by -80 deg, we close by +80 deg.
        alpha_close = np.radians(80)
        why = reorient(r, held_lid_close, angle=alpha_close, pivot=p_hinge_xyz)
        if why:
            return s.fail(why)
            
        let_go(r, held_lid_close)

    return None

