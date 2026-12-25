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
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')

        # The chest is roughly in front of the arm's base.
        # lid.normal is the unit vector across the long side (the depth axis).
        norm = lid.normal
        if norm is None:
            # Fallback to a vector pointing away from the base
            norm = np.array([1.0, 0.0])
        else:
            # Ensure norm points away from the base (towards the hinge at the back).
            if np.dot(norm, lid.center) < 0:
                norm = -norm
        
        # The hinge is at the back edge of the lid plate.
        # lid.width is the depth of the chest.
        hinge_xy = lid.center + norm * (lid.width / 2)
        # The hinge axis is at the top edge of the lid plate.
        hinge_z = lid.knob.base_top
        stored_hinge_xyz = np.r_[hinge_xy, hinge_z]

        # Pick the knob. We target the knob's center directly.
        # Using a simple place_at for the knob center.
        dest_knob = place_at(lid.knob.center, z=0)
        held, why = pick_for(r, lid, dest_knob)
        if held is None:
            return s.fail(why)

        # Swing the lid open (up and back). 
        # We use smaller increments for reorient to avoid IK failures.
        # angle < 0 rotates the knob away from the base.
        for target_angle in [-0.6, -1.2]:
            why_re = reorient(r, held, angle=target_angle, pivot=stored_hinge_xyz)
            if why_re:
                # If a step fails, try a slightly smaller angle to at least get it open.
                if target_angle == -1.2:
                    why_re = reorient(r, held, angle=-0.8, pivot=stored_hinge_xyz)
                    if why_re: return s.fail(why_re)
                else:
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
        # After opening, the chest interior should be seen as a 'tray'.
        chest = sc.find('tray')
        cube = sc.find('block')
        
        if chest is None or cube is None:
            # Robust fallback: use blocks by size.
            blocks = sc.all(kind='block')
            if not blocks or len(blocks) < 2:
                return s.fail('perception')
            sorted_blocks = sorted(blocks, key=lambda b: b.length * b.width, reverse=True)
            chest, cube = sorted_blocks[0], sorted_blocks[1]

        # Place cube inside the chest. Floor height is typically 4mm.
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
        # Find the lid again (now open).
        lid = sc.find('lid')
        if lid is None:
            # An open lid might be seen as a 'block'.
            blocks = sc.all(kind='block', exclude=(cube if cube else ()))
            if not blocks:
                return s.fail('perception')
            lid = sorted(blocks, key=lambda b: b.length * b.width, reverse=True)[0]

        # Pick the knob to close it.
        # Since it's now tilted, the 'center' might be shifted.
        # We use a look or a reasonable guess.
        dest_knob = place_at(lid.center, z=0)
        held, why = pick_for(r, lid, dest_knob)
        if held is None:
            return s.fail(why)

        # Swing the lid shut (down and forward).
        # We move back towards angle 0.
        for target_angle in [0.6, 0.0]:
            # Note: angle in reorient is absolute relative to grasp's top-down pose.
            # Since we re-picked, we calculate the required pitch to reach 0.
            # If the lid is open at -1.2 rad, we need a relative change of +1.2.
            # But the target angle is based on the grasp pose.
            # To return to shut (0 rad), we aim for an angle that represents the shut position.
            # However, the reorient docs say angle is from the grasp's top-down pose.
            # To close, we want to move it back to flat.
            # Let's try target_angle=0.0 (shut).
            why_re = reorient(r, held, angle=target_angle, pivot=stored_hinge_xyz)
            if why_re:
                # Try a slightly more positive angle if 0 fails (due to tolerance).
                if target_angle == 0.0:
                    why_re = reorient(r, held, angle=0.1, pivot=stored_hinge_xyz)
                    if why_re: return s.fail(why_re)
                else:
                    return s.fail(why_re)

        # Release the knob.
        curr_pos = held.where(r)
        put_place = place_at(curr_pos[:2], z=curr_pos[2])
        why_put = put(r, held, put_place)
        if why_put:
            return s.fail(why_put)

    return None
