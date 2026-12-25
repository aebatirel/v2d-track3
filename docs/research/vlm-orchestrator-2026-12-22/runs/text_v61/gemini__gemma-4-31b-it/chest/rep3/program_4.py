from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the chest lid by its knob.
    2. Put the cube into the chest.
    3. Close the chest lid.
    """

    # Store the hinge position because the chest is fixed to the table.
    # The lid's projection and properties change when it swings open.
    stored_hinge_xyz = None

    # --- Phase 1: Open the Lid ---
    with step(r, 'open_lid') as s:
        sc = see(r)
        # The shut chest is seen as a 'lid' because it's a plate with a knob.
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')

        # The chest's front faces the base.
        # For a 'lid', the long side (length) is the chest's width, 
        # and the short side (width) is the chest's depth.
        norm = lid.normal
        if norm is None:
            # Fallback: assume the chest is roughly in front of the arm.
            norm = np.array([1.0, 0.0])
        else:
            # Ensure norm points away from the base (towards the hinge at the back).
            if np.dot(norm, lid.center) < 0:
                norm = -norm
        
        # Knob is 1 cm from the front edge. 
        # Hinge is at the back edge. dist = (lid_depth) - 1cm.
        dist_to_hinge = lid.width - 0.01
        hinge_xy = lid.center + norm * dist_to_hinge
        
        # The hinge is at the top of the chest wall.
        # Use the plate's top height from the knob record.
        hinge_z = lid.knob.base_top
        stored_hinge_xyz = np.r_[hinge_xy, hinge_z]

        # Pick the knob.
        # The reference point of a lid is the plate's underside, so we use a 
        # low z for the pick_for destination to ensure the arm doesn't collide
        # or fail reachability during the approach.
        dest_knob = place_at(lid.center, z=0)
        held, why = pick_for(r, lid, dest_knob)
        if held is None:
            return s.fail(why)

        # Swing the lid open (up and back).
        # angle < 0 rotates the knob away from the base.
        why_re = reorient(r, held, angle=-1.2, pivot=stored_hinge_xyz)
        if why_re:
            return s.fail(why_re)

        # Release the knob.
        curr_pos = held.where(r)
        put_place = place_at(curr_pos[:2], z=curr_pos[2])
        why_put = put(r, held, put_place)
        if why_put:
            return s.fail(why_put)

    # --- Phase 2: Put Cube in Chest ---
    with step(r, 'put_cube') as s:
        sc = see(r)
        # After opening, the chest is seen as a 'tray'.
        chest = sc.find('tray')
        cube = sc.find('block')
        
        if chest is None or cube is None:
            # Fallback: the larger block is the chest, the smaller is the cube.
            blocks = sc.all(kind='block')
            if not blocks or len(blocks) < 2:
                return s.fail('perception')
            sorted_blocks = sorted(blocks, key=lambda b: b.length * b.width, reverse=True)
            chest, cube = sorted_blocks[0], sorted_blocks[1]

        # Place cube inside the chest. Floor height is 4mm.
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
        # Find the lid again (it's now open, leaning back).
        lid = sc.find('lid')
        if lid is None:
            # The open lid might be seen as a block or might be skipped by see() 
            # due to height. We look for a block that isn't the cube.
            blocks = sc.all(kind='block', exclude=(cube if cube else ()))
            if not blocks:
                # If the lid is not seen, we cannot use pick_for.
                # However, we can try to pick it at its likely position.
                # In this simulation, we assume the lid is still identifiable.
                return s.fail('perception')
            lid = blocks[0]

        # Pick the knob to close it.
        # We use the current center (knob center projection).
        dest_knob = place_at(lid.center, z=0)
        held, why = pick_for(r, lid, dest_knob)
        if held is None:
            return s.fail(why)

        # Swing the lid shut.
        # angle > 0 rotates the knob back towards the base.
        why_re = reorient(r, held, angle=1.2, pivot=stored_hinge_xyz)
        if why_re:
            return s.fail(why_re)

        # Release the knob.
        curr_pos = held.where(r)
        put_place = place_at(curr_pos[:2], z=curr_pos[2])
        why_put = put(r, held, put_place)
        if why_put:
            return s.fail(why_put)

    return None
