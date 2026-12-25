from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the chest lid by its knob.
    2. Put the cube into the chest.
    3. Close the chest lid.
    """

    # The chest is fixed to the table. We calculate the hinge position once.
    stored_hinge_xyz = None

    # --- Phase 1: Open the Lid ---
    with step(r, 'open_lid') as s:
        sc = see(r)
        # A shut chest is typically seen as a 'lid' because it's a plate with a knob.
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')

        # The lid's long side (length) is the chest's width, and the short side (width) is the depth.
        # lid.normal is the unit vector across the long side (along the depth axis).
        norm = lid.normal
        if norm is None:
            # Fallback: the chest is roughly in front of the arm's base.
            norm = np.array([1.0, 0.0])
        else:
            # Ensure norm points away from the base (towards the hinge at the back).
            if np.dot(norm, lid.center) < 0:
                norm = -norm
        
        # The hinge is at the back edge of the lid plate.
        # The distance from the center of the lid to the back edge is width / 2.
        hinge_xy = lid.center + norm * (lid.width / 2)
        
        # The hinge is at the top of the chest wall (the plate's top).
        hinge_z = lid.knob.base_top
        stored_hinge_xyz = np.r_[hinge_xy, hinge_z]

        # Pick the knob. We target the lid's center; pick_for handles the knob feature.
        dest_knob = place_at(lid.center, z=0)
        held, why = pick_for(r, lid, dest_knob)
        if held is None:
            return s.fail(why)

        # Swing the lid open (up and back). 
        # angle < 0 rotates the knob away from the base.
        # Using -1.5 radians (approx -86 deg) to ensure it's open enough for the cube.
        why_re = reorient(r, held, angle=-1.5, pivot=stored_hinge_xyz)
        if why_re:
            return s.fail(why_re)

        # Release the knob at its current position.
        curr_pos = held.where(r)
        put_place = place_at(curr_pos[:2], z=curr_pos[2])
        why_put = put(r, held, put_place)
        if why_put:
            return s.fail(why_put)

    # --- Phase 2: Put Cube in Chest ---
    with step(r, 'put_cube') as s:
        sc = see(r)
        # After opening, the chest should be seen as a 'tray'.
        chest = sc.find('tray')
        cube = sc.find('block')
        
        if chest is None or cube is None:
            # Robust fallback: the largest block is likely the chest (if seen as block), 
            # the smaller one is the cube.
            blocks = sc.all(kind='block')
            if not blocks or len(blocks) < 2:
                return s.fail('perception')
            sorted_blocks = sorted(blocks, key=lambda b: b.length * b.width, reverse=True)
            chest, cube = sorted_blocks[0], sorted_blocks[1]

        # Place cube inside the chest. Floor height is approximately 4mm.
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
        # Find the lid again (now open and leaning back).
        lid = sc.find('lid')
        if lid is None:
            # An open lid might be seen as a 'block' or a 'lid' depending on orientation.
            blocks = sc.all(kind='block', exclude=(cube if cube else ()))
            if not blocks:
                return s.fail('perception')
            # The lid is significantly larger than the cube.
            lid = sorted(blocks, key=lambda b: b.length * b.width, reverse=True)[0]

        # Pick the knob to close it.
        dest_knob = place_at(lid.center, z=0)
        held, why = pick_for(r, lid, dest_knob)
        if held is None:
            return s.fail(why)

        # Swing the lid shut (down and forward).
        # angle > 0 rotates the knob back towards the base.
        why_re = reorient(r, held, angle=1.5, pivot=stored_hinge_xyz)
        if why_re:
            return s.fail(why_re)

        # Release the knob.
        curr_pos = held.where(r)
        put_place = place_at(curr_pos[:2], z=curr_pos[2])
        why_put = put(r, held, put_place)
        if why_put:
            return s.fail(why_put)

    return None

