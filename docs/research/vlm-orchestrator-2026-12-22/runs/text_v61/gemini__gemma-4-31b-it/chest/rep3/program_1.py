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
        knob = sc.find('knob')
        if lid is None or knob is None:
            return s.fail('perception')

        # Ensure the lid's normal points away from the robot base (towards the hinge).
        # The chest's front faces the base, so the normal along the short axis 
        # that points away from the base is the one pointing to the hinge.
        norm = lid.normal
        if np.dot(norm, lid.center) < 0:
            norm = -norm
        
        # Hinge is at the back top edge of the chest.
        # lid.width is the short side (depth).
        hinge_xy = lid.center + norm * (lid.width / 2)
        hinge_z = lid.knob.base_top
        hinge_xyz = np.r_[hinge_xy, hinge_z]

        # Pick the knob.
        dest_knob = place_at(knob.center, z=knob.top)
        held, why = pick_for(r, knob, dest_knob)
        if held is None:
            return s.fail(why)

        # Swing the lid open (up and back).
        # angle > 0 turns the part's top towards the base (lifts it).
        # 1.6 rad is approx 91 degrees, well within the 110 deg limit.
        why_re = reorient(r, held, angle=1.6, pivot=hinge_xyz)
        if why_re:
            return s.fail(why_re)

        # Release the knob while the lid is open.
        # We use a Place at the current TCP position to ensure a clean release.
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
            # Fallback: the chest might still be a 'block' or the cube missed.
            # We prioritize the smallest block for the cube.
            blocks = sc.all(kind='block')
            if not blocks:
                return s.fail('perception')
            # The chest is likely the larger block.
            sorted_blocks = sorted(blocks, key=lambda b: b.length * b.width, reverse=True)
            if len(sorted_blocks) < 2:
                return s.fail('perception')
            chest, cube = sorted_blocks[0], sorted_blocks[1]

        # Place cube inside the chest. Floor is given as 4mm thick.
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
        knob = sc.find('knob')
        if knob is None:
            return s.fail('perception')

        # Pick the knob again.
        dest_knob = place_at(knob.center, z=knob.top)
        held, why = pick_for(r, knob, dest_knob)
        if held is None:
            return s.fail(why)

        # Swing the lid back to shut (angle 0 is the top-down pose).
        why_re = reorient(r, held, angle=0, pivot=hinge_xyz)
        if why_re:
            return s.fail(why_re)

        # Release the knob.
        curr_pos = held.where(r)
        put_place = place_at(curr_pos[:2], z=curr_pos[2])
        why_put = put(r, held, put_place)
        if why_put:
            return s.fail(why_put)

    return None
