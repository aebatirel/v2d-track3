from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the chest lid by its knob.
    2. Put the cube into the chest.
    3. Close the chest lid.
    """

    # --- Phase 1: Open the Lid ---
    with step(r, 'open_lid') as s:
        sc = see(r)
        # The shut chest is seen as a 'lid' because it's a plate with a knob.
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')

        # The chest's front faces the base. The lid's normal is its short axis (depth).
        # We need the vector pointing from the front (knob) to the back (hinge).
        # Since the front faces the base, the back is away from the base.
        norm = lid.normal
        if np.dot(norm, lid.center) < 0:
            norm = -norm
        
        # The lid's depth is lid.width (since length >= width).
        # The knob is 1 cm from the front edge. The hinge is at the back edge.
        # Distance from knob (lid.center) to hinge is approximately (lid.width - 0.01).
        dist_to_hinge = lid.width - 0.01
        hinge_xy = lid.center + norm * dist_to_hinge
        hinge_z = lid.knob.base_top
        hinge_xyz = np.r_[hinge_xy, hinge_z]

        # Pick the lid (the library picks a 'lid' by its knob).
        # We use a place at the knob's current position.
        dest_knob = place_at(lid.center, z=lid.top)
        held, why = pick_for(r, lid, dest_knob)
        if held is None:
            return s.fail(why)

        # Swing the lid open (up and back).
        # For an arm in front of the chest, angle < 0 turns the part's top AWAY from the base.
        # Moving the knob away from the base (towards +x) opens the lid.
        why_re = reorient(r, held, angle=-1.6, pivot=hinge_xyz)
        if why_re:
            return s.fail(why_re)

        # Release the knob while the lid is open.
        curr_pos = held.where(r)
        put_place = place_at(curr_pos[:2], z=curr_pos[2])
        why_put = put(r, held, put_place)
        if why_put:
            return s.fail(why_put)

    # --- Phase 2: Put Cube in Chest ---
    with step(r, 'put_cube') as s:
        sc = see(r)
        # After opening, the chest is likely seen as a 'tray'.
        chest = sc.find('tray')
        cube = sc.find('block')
        
        if chest is None or cube is None:
            # Fallback: search for the chest as the larger block.
            blocks = sc.all(kind='block')
            if not blocks:
                return s.fail('perception')
            sorted_blocks = sorted(blocks, key=lambda b: b.length * b.width, reverse=True)
            if len(sorted_blocks) < 2:
                return s.fail('perception')
            chest, cube = sorted_blocks[0], sorted_blocks[1]

        # Place cube inside the chest. Floor is 4mm thick.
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
        # Find the lid again (it might be seen as 'lid' or 'block' now).
        lid = sc.find('lid')
        if lid is None:
            # Fallback to finding the larger block that isn't the cube.
            blocks = sc.all(kind='block')
            # The cube is already inside the chest, so we look for the chest's lid.
            lid = sc.find('block', exclude=(cube if cube else ()))
            if lid is None:
                return s.fail('perception')

        # Use the same hinge calculation.
        # Note: if we use the new look, we must re-verify the normal.
        norm = lid.normal if lid.normal is not None else np.r_[1, 0]
        if norm is not None and np.dot(norm, lid.center) < 0:
            norm = -norm
        
        # If lid was found as a block, we approximate width.
        depth = lid.width if lid.width else 0.06
        dist_to_hinge = depth - 0.01
        hinge_xy = lid.center + norm * dist_to_hinge
        hinge_z = lid.top # Simplified
        hinge_xyz = np.r_[hinge_xy, hinge_z]

        # Pick the lid/knob again.
        dest_knob = place_at(lid.center, z=lid.top)
        held, why = pick_for(r, lid, dest_knob)
        if held is None:
            return s.fail(why)

        # Swing the lid back to shut.
        # Since the lid is currently open (knob is back/high),
        # and we are picking it from above, we need to rotate the hand
        # TOWARDS the base to push the knob forward and down.
        why_re = reorient(r, held, angle=1.6, pivot=hinge_xyz)
        if why_re:
            return s.fail(why_re)

        # Release the knob.
        curr_pos = held.where(r)
        put_place = place_at(curr_pos[:2], z=curr_pos[2])
        why_put = put(r, held, put_place)
        if why_put:
            return s.fail(why_put)

    return None
