from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the hinged lid by its knob.
    2. Place the cube into the chest.
    3. Close the lid.
    """

    # --- Phase 1: Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')
        
        # The chest is rectangular, fixed to the table, front towards the arm.
        # u_back is the direction from the base axis towards the back of the chest.
        u_back = radial(lid.center)
        
        # Hinge is at the back top edge of the chest.
        # Lid width (depth) is lid.width.
        p_hinge = lid.center + (lid.width / 2) * u_back
        z_hinge = lid.knob.base_top # Height of the plate's top surface
        
        # Knob is 1cm from the front edge. 
        # Distance from front edge to center is width / 2.
        # Distance from knob to center is (width / 2) - 0.01.
        p_knob_shut = lid.center - (lid.width / 2 - 0.01) * u_back
        z_knob_shut = lid.knob.top
        
        # Distance from knob to hinge (radius of rotation).
        l_dist = np.linalg.norm(p_knob_shut - p_hinge)
        
        def get_arc_pos(theta_deg):
            """Returns the XYZ of the knob for a given lid angle (degrees)."""
            theta = np.radians(theta_deg)
            # The lid rotates around p_hinge. At 0 deg, knob is at p_knob_shut.
            xy = p_hinge - l_dist * np.cos(theta) * u_back
            z = z_hinge + l_dist * np.sin(theta)
            return np.r_[xy, z]

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # To avoid 'later_unreachable' in pick_for (which checks a hover/put sequence),
        # we use the lower-level pick with a precise grasp for the knob.
        def knob_grasp_shut(attempt):
            return plan_grasp(
                r, p_knob_shut[:2], 0.02, z_knob_shut, 
                z=z_knob_shut, floor=z_hinge, 
                az=[np.arctan2(u_back[1], u_back[0]) + np.pi/2, 
                    np.arctan2(u_back[1], u_back[0]) - np.pi/2]
            )

        held_lid, why = pick(r, knob_grasp_shut, retries=1)
        if held_lid is None:
            return s.fail(why)
        
        # Open the lid to 110 degrees.
        for deg in [45, 90, 110]:
            target = get_arc_pos(deg)
            r.move_line(target, T=1.2)
        
        let_go(r, held_lid)
        r.home()

    # --- Phase 3: Place the Cube ---
    with step(r, 'place_cube') as s:
        sc = see(r)
        # Look for the cube (block). The lid might now be seen as a block.
        blocks = sc.all(kind='block')
        if not blocks:
            return s.fail('perception')
        
        # The cube is on the table, while the lid is swung up.
        # Filter for the block that is not the lid.
        cube_part = None
        for b in blocks:
            if b.id != lid.id and b.base < 0.02:
                cube_part = b
                break
        
        if cube_part is None:
            # Fallback: pick the block furthest from the hinge if several found.
            cube_part = max(blocks, key=lambda b: np.linalg.norm(b.center - p_hinge))
        
        # Use the center of the lid as the destination inside the chest.
        # Chest walls are ~4mm thick; lid.center is safe.
        # compliant=True helps with the fit.
        dest = place_at(lid.center, z=0.004, compliant=True, hover=0.1)
        
        held_cube, why = pick_for(r, cube_part, dest, at='auto')
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest)
        if why:
            return s.fail(why)

    # --- Phase 4: Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the knob of the open lid. It's often seen as a block.
        p_open = get_arc_pos(110)
        
        knob_part = None
        # Find a block near the open knob position.
        candidates = sc.all(kind='block')
        for b in candidates:
            if np.linalg.norm(b.center - p_open[:2]) < 0.08:
                knob_part = b
                break
        
        if knob_part is None:
            knob_part = sc.get(lid) # fallback to original id
            
        if knob_part is None:
            return s.fail('perception')
        
        def knob_grasp_open(attempt):
            # Grasp at the open position.
            return plan_grasp(
                r, p_open[:2], 0.02, p_open[2], 
                z=p_open[2], floor=z_hinge,
                az=[np.arctan2(u_back[1], u_back[0]) + np.pi/2, 
                    np.arctan2(u_back[1], u_back[0]) - np.pi/2]
            )
        
        held_lid_close, why = pick(r, knob_grasp_open, retries=1)
        if held_lid_close is None:
            return s.fail(why)
        
        # Move the lid back along the arc to shut it (0 degrees).
        for deg in [90, 45, 0]:
            target = get_arc_pos(deg)
            r.move_line(target, T=1.2)
            
        let_go(r, held_lid_close)
        r.home()
        
    return None
