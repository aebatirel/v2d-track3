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

        # The chest's front faces the base.
        # For a 'lid', the long axis is the chest's width.
        # The normal is the unit vector across the long side (the depth vector).
        norm = lid.normal
        if norm is None:
            # Fallback to a vector pointing away from the base
            norm = np.array([1.0, 0.0])
        else:
            # Ensure norm points away from the base (towards the hinge)
            if np.dot(norm, lid.center) < 0:
                norm = -norm
        
        # Knob is 1 cm from the front edge. Lid width is the depth.
        # Distance from knob (lid.center) to hinge (back edge)
        dist_to_hinge = lid.width - 0.01
        hinge_xy = lid.center + norm * dist_to_hinge
        
        # The hinge is at the plate's top height.
        # Use plate_top if available in the lid record (as seen in traces)
        # or base_top from the knob record (as per API).
        hinge_z = getattr(lid, 'plate_top', 0.04)
        if lid.knob and hasattr(lid.knob, 'base_top'):
            hinge_z = lid.knob.base_top
        
        hinge_xyz = np.r_[hinge_xy, hinge_z]

        # Pick the knob. 
        # Set z=0 for the reference point (plate underside) to avoid 'out of reach'
        # errors during the approach (carry_lower).
        dest_knob = place_at(lid.center, z=0)
        held, why = pick_for(r, lid, dest_knob)
        if held is None:
            return s.fail(why)

        # Swing the lid open (up and back).
        # A negative angle rotates the part's top (knob) away from the base.
        # We use a slightly smaller angle (~70 deg) to be safe with reach.
        why_re = reorient(r, held, angle=-1.2, pivot=hinge_xyz)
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

        # Place cube inside the chest. Floor is ~4mm.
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
            # Fallback: find the block that isn't the cube.
            blocks = sc.all(kind='block', exclude=(cube if cube else ()))
            if not blocks:
                return s.fail('perception')
            lid = blocks[0]

        # Re-calculate hinge. The lid may have shifted.
        norm = lid.normal if lid.normal is not None else np.r_[1, 0]
        if np.dot(norm, lid.center) < 0:
            norm = -norm
        
        depth = lid.width if lid.width else 0.06
        dist_to_hinge = depth - 0.01
        hinge_xy = lid.center + norm * dist_to_hinge
        
        hinge_z = getattr(lid, 'plate_top', 0.04)
        if lid.knob and hasattr(lid.knob, 'base_top'):
            hinge_z = lid.knob.base_top
        hinge_xyz = np.r_[hinge_xy, hinge_z]

        # Pick the knob to close it.
        dest_knob = place_at(lid.center, z=0)
        held, why = pick_for(r, lid, dest_knob)
        if held is None:
            return s.fail(why)

        # Swing the lid shut.
        # A positive angle rotates the knob back towards the base.
        why_re = reorient(r, held, angle=1.2, pivot=hinge_xyz)
        if why_re:
            return s.fail(why_re)

        # Release the knob.
        curr_pos = held.where(r)
        put_place = place_at(curr_pos[:2], z=curr_pos[2])
        why_put = put(r, held, put_place)
        if why_put:
            return s.fail(why_put)

    return None
