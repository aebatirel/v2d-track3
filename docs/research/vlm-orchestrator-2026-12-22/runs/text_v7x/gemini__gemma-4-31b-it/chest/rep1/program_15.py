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
        
        # Lid center for 'lid' kind is the knob center.
        p_knob_shut = lid.center
        u_back = radial(p_knob_shut)
        
        # Lid width is the plate depth. 
        # Knob is 1cm from the front edge.
        # Distance from knob to back edge (hinge) = width - 0.01.
        l_dist = lid.width - 0.01
        p_hinge = p_knob_shut + l_dist * u_back
        z_hinge = lid.knob.base_top # height of the lid plate
        
        def get_arc_pos(theta_deg):
            """Returns the XYZ of the knob for a given lid angle (degrees)."""
            theta = np.radians(theta_deg)
            # Rotate around p_hinge. 0 deg = shut (knob at p_knob_shut).
            xy = p_hinge - l_dist * np.cos(theta) * u_back
            z = z_hinge + l_dist * np.sin(theta)
            return np.r_[xy, z]

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Grasp the knob at the shut position.
        def knob_grasp_shut(attempt):
            # Azimuth for the jaws: perpendicular to the u_back vector.
            az_base = np.arctan2(u_back[1], u_back[0])
            return plan_grasp(
                r, p_knob_shut, 0.02, lid.knob.top, 
                z=lid.knob.top, floor=z_hinge, 
                ref=np.r_[p_knob_shut, lid.knob.top],
                az=[az_base + np.pi/2, az_base - np.pi/2]
            )

        held_lid, why = pick(r, knob_grasp_shut, retries=1)
        if held_lid is None:
            return s.fail(why)
        
        # Open the lid to 100 degrees (sufficient to put the cube in).
        # Use a few intermediate points to ensure a smooth arc.
        for deg in [45, 90, 100]:
            target = get_arc_pos(deg)
            r.move_line(target, T=1.2)
        
        let_go(r, held_lid)
        r.home()

    # --- Phase 3: Place the Cube ---
    with step(r, 'place_cube') as s:
        sc = see(r)
        # The open lid might be detected as a block. Find the actual cube.
        blocks = sc.all(kind='block')
        if not blocks:
            return s.fail('perception')
        
        # Filter for the block that is on the table (base ~ 0) and not the lid.
        cube_part = None
        for b in blocks:
            if b.base < 0.02 and b.id != lid.id:
                cube_part = b
                break
        if cube_part is None:
            # Fallback: block furthest from the hinge.
            cube_part = max(blocks, key=lambda b: np.linalg.norm(b.center - p_hinge))
        
        # Destination: middle of the chest interior.
        # Chest depth is lid.width. Front edge is at p_knob_shut - 0.01 * u_back.
        # Center is roughly (front + back) / 2.
        p_chest_center = p_knob_shut + (lid.width / 2 - 0.01) * u_back
        dest = place_at(p_chest_center, z=0.004, hover=0.1)
        
        held_cube, why = pick_for(r, cube_part, dest, at='auto')
        if held_cube is None:
            return s.fail(why)
        
        # Use compliant descent to help the cube slide into the chest.
        why = put(r, held_cube, dest, compliant=True)
        if why:
            return s.fail(why)
        r.home()

    # --- Phase 4: Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Find the knob at its open position.
        p_open = get_arc_pos(100)
        
        knob_part = None
        candidates = sc.all(kind='block') # Open lid often appears as block
        for b in candidates:
            if np.linalg.norm(b.center - p_open[:2]) < 0.08:
                knob_part = b
                break
        if knob_part is None:
            knob_part = sc.get(lid) # Fallback to the lid object
            
        if knob_part is None:
            return s.fail('perception')
        
        def knob_grasp_open(attempt):
            az_base = np.arctan2(u_back[1], u_back[0])
            return plan_grasp(
                r, p_open[:2], 0.02, p_open[2], 
                z=p_open[2], floor=z_hinge,
                ref=p_open,
                az=[az_base + np.pi/2, az_base - np.pi/2]
            )
        
        held_lid_close, why = pick(r, knob_grasp_open, retries=1)
        if held_lid_close is None:
            return s.fail(why)
        
        # Move the lid back along the arc to shut it (0 degrees).
        for deg in [70, 40, 0]:
            target = get_arc_pos(deg)
            r.move_line(target, T=1.2)
            
        let_go(r, held_lid_close)
        r.home()
        
    return None
