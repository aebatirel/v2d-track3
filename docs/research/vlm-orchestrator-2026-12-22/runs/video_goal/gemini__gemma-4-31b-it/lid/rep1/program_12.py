from lib3 import *
import numpy as np

def run(r, sk, **options):
    """
    Task analysis based on the video:
    1. Remove the lid from the pot and place it aside on the table.
    2. Lift the pot and put it back down in the same spot.
    3. Pick up the lid and put it back on the pot.

    Key robot capabilities used:
    - see(r): perceives parts. A pot with its lid is perceived as a 'lid'. An open pot is a 'cup'.
    - pick_for(..., at='rim'): handles grasping the top edge of a cup/pot, which is necessary 
      because the pot's body diameter (84-108mm) exceeds the gripper's max width (80mm).
    - place_on(pot, lid, depth=0.008): creates a place on the pot for the lid, with depth
      accounting for the 8mm skirt to prevent collisions during the carry.
    - compliant=True in put(): helps the lid's skirt slide into the pot.
    """

    # --- Step 1: Remove the lid from the pot ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        # At the start, a pot with its lid is identified as a 'lid' part by the library.
        lid_assembly = sc.find('lid')
        if lid_assembly is None:
            return s.fail('perception_lid_assembly')

        # Find a place to put the lid aside on the table.
        lid_place_aside = place_aside(r, lid_assembly, dist=0.15)
        if lid_place_aside is None:
            # Retry with a smaller distance if 15cm is unreachable.
            lid_place_aside = place_aside(r, lid_assembly, dist=0.12)
            if lid_place_aside is None:
                return s.fail('unreachable_aside')

        # pick_for handles 'lid' types by grasping the knob.
        held_lid, why = pick_for(r, lid_assembly, lid_place_aside)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, lid_place_aside)
        if why:
            return s.fail(why)

    # Required checkpoint: the lid is set down on the table and will be picked up later.
    r.checkpoint('aside', target=lid_place_aside.xy)

    # --- Step 2: Lift the pot and put it back down ---
    with step(r, 'lift_pot') as s:
        sc = see(r)
        # After removing the lid, the open pot is identified as a 'cup'.
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception_pot')

        # The goal is to lift the pot and put it back in its original spot.
        pot_place = place_at(pot.center, z=0.0)

        # The pot's body is too wide (84-108mm) for a 'mid' grasp (max 80mm).
        # 'at=rim' grasps the top edge of the pot, which is thin (3mm) and fits.
        held_pot, why = pick_for(r, pot, pot_place, at='rim')
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, pot_place)
        if why:
            return s.fail(why)

    # --- Step 3: Replace the lid on the pot ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        # Find the lid we put aside and the pot.
        lid = sc.find('lid', near=lid_place_aside.xy)
        pot = sc.find('cup')
        if lid is None or pot is None:
            return s.fail('perception_final')

        # The lid has a skirt 8mm deep. depth=0.008 ensures the skirt clears 
        # the pot's rim during the movement.
        lid_place_on = place_on(pot, lid, depth=0.008)
        
        # Pick the lid by the knob.
        held_lid, why = pick_for(r, lid, lid_place_on)
        if held_lid is None:
            return s.fail(why)
        
        # Use compliant=True to allow the skirt to align and slide into the pot.
        why = put(r, held_lid, lid_place_on, compliant=True)
        if why:
            return s.fail(why)

    return None

