from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the hinged lid by its knob.
    2. Put the cube that lies on the table into the chest.
    3. Swing the lid shut.
    """

    # --- Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')

    # --- Lid Geometry ---
    # lid.center is the knob's XY center.
    # lid.width is the depth of the chest.
    # The knob is 1 cm from the front edge.
    # Thus, distance from knob to hinge is lid.width - 0.01.
    norm = lid.normal
    # Ensure norm points towards the hinge (farthest from the base)
    cand1 = lid.center + norm * (lid.width - 0.01)
    cand2 = lid.center - norm * (lid.width - 0.01)
    hinge_xy = cand1 if np.linalg.norm(cand1) > np.linalg.norm(cand2) else cand2
    
    radius_vec = lid.center - hinge_xy
    L = np.linalg.norm(radius_vec)
    z_plate = lid.knob.base_top
    # Reference height for the knob center
    # lid.top is the top of the knob ball.
    z_knob_center = lid.top - (lid.knob.radius if lid.knob else 0.009)

    # --- Phase 1: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Target the knob center. Since it's the highest point, pick_for should grasp it.
        dest_knob = place_at(lid.center, z=0)
        held, why = pick_for(r, lid, dest_knob)
        if held is None:
            return s.fail(why)

        # Use a constant top-down orientation for the grip
        # The ball is smooth, so it rotates in the jaws.
        R_grip = topdown_R(held.plan.az)

        # Move in an arc from theta=0 (shut) to theta=pi/2 (open)
        # P(theta) = hinge_xy + cos(theta)*radius_vec + (0,0, z_plate + L*sin(theta))
        # Note:We adjust the height to start at z_knob_center and end at z_knob_center + L
        angles = [0.0, np.pi/4, np.pi/2]
        for theta in angles:
            target_pos = np.r_[hinge_xy + np.cos(theta) * radius_vec, 
                                z_knob_center + L * np.sin(theta)]
            r.move_line(target_pos, R_grip, T=1.5)

        # Release the knob
        curr_pos = held.where(r)
        put_place = place_at(curr_pos[:2], z=curr_pos[2])
        why_put = put(r, held, put_place)
        if why_put:
            return s.fail(why_put)

    # --- Phase 2: Put Cube in Chest ---
    with step(r, 'put_cube') as s:
        sc = see(r)
        # The chest interior should now be seen as a tray or block with hollow.
        chest = sc.find('tray')
        if chest is None:
            # Fallback: find the block nearest to the hinge
            chest = sc.find('block', near=hinge_xy, within=0.2)
        
        cube = sc.find('block', exclude=(chest,) if chest else ())
        if chest is None or cube is None:
            return s.fail('perception')

        # Put the cube inside. The chest floor is 4mm.
        dest_cube = place_in(chest, cube, floor=0.004)
        held, why = pick_for(r, cube, dest_cube)
        if held is None:
            return s.fail(why)

        why_put = put(r, held, dest_cube)
        if why_put:
            return s.fail(why_put)

    # --- Phase 3: Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # The lid might still be a 'lid' or now a 'block'
        lid_now = sc.get(lid.id)
        if lid_now is None:
            # Find the block that represents the open lid (near the hinge)
            blocks = sc.all(kind='block')
            if not blocks: return s.fail('perception')
            lid_now = min(blocks, key=lambda b: np.linalg.norm(b.center - hinge_xy))

        # The knob is now at theta=pi/2
        knob_xy_open = hinge_xy + np.cos(np.pi/2) * radius_vec
        z_knob_open = z_knob_center + L * np.sin(np.pi/2)
        
        dest_knob_open = place_at(knob_xy_open, z=0)
        held, why = pick_for(r, lid_now, dest_knob_open)
        if held is None:
            return s.fail(why)

        R_grip = topdown_R(held.plan.az)

        # Move in an arc back from theta=pi/2 to theta=0
        angles = [np.pi/2, np.pi/4, 0.0]
        for theta in angles:
            target_pos = np.r_[hinge_xy + np.cos(theta) * radius_vec, 
                                z_knob_center + L * np.sin(theta)]
            r.move_line(target_pos, R_grip, T=1.5)

        # Release the knob
        curr_pos = held.where(r)
        put_place = place_at(curr_pos[:2], z=curr_pos[2])
        why_put = put(r, held, put_place)
        if why_put:
            return s.fail(why_put)

    return None

