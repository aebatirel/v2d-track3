from lib3 import *
import numpy as np

def run(r, sk, **options):
    """
    Task Analysis:
    1. Remove the lid from the pot and place it aside on the table.
    2. Lift the pot and put it back down in its original spot.
    3. Pick up the lid and put it back on the pot.

    Engineering Choices:
    - Part Identification:
      - A pot with its lid on top is perceived as a 'lid' part by the library.
      - An open pot is perceived as a 'cup'.
    - Grasping the Pot:
      - The pot's outer diameter (84-108 mm) exceeds the gripper's maximum width (80 mm).
      - A rim grasp (at='rim') will fail with 'too_wide' because the library attempts to 
        grasp across the diameter.
      - The pot has a handle (as seen in the video). Using at='auto' (the default) allows
        the library to identify and utilize the handle for the grasp.
    - Lid Handling:
      - The lid is grasped by its knob.
      - To place the lid back on the pot, 'depth=0.008' is used in place_on to account for 
        the 8mm skirt, ensuring the bottom of the skirt clears the pot's rim during transport.
      - 'compliant=True' in the final put() call allows the skirt to slide into the pot 
        even with small alignment errors.
    """

    # --- Step 1: Remove the lid from the pot ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        # The initial assembly (pot + lid) is recognized as a 'lid' part.
        lid_assembly = sc.find('lid')
        if lid_assembly is None:
            return s.fail('perception_lid_assembly')

        # Find a place to put the lid aside.
        lid_place_aside = place_aside(r, lid_assembly, dist=0.15)
        if lid_place_aside is None:
            # Fallback to a shorter distance if 15cm is unreachable.
            lid_place_aside = place_aside(r, lid_assembly, dist=0.12)
            if lid_place_aside is None:
                return s.fail('unreachable_aside')

        # Pick the lid by the knob.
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
        # After lid removal, the open pot is identified as a 'cup'.
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception_pot')

        # The goal is to lift the pot and put it back in the same spot.
        pot_place = place_at(pot.center, z=0.0)

        # IMPORTANT: 'at=rim' failed because the pot is too wide (> 80mm).
        # 'at=auto' (default) will prioritize the handle if detected, which is necessary here.
        held_pot, why = pick_for(r, pot, pot_place, at='auto')
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, pot_place)
        if why:
            return s.fail(why)

    # --- Step 3: Replace the lid on the pot ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        # Find the lid that was put aside and the open pot.
        lid = sc.find('lid', near=lid_place_aside.xy)
        pot = sc.find('cup')
        if lid is None or pot is None:
            return s.fail('perception_final')

        # The lid's skirt is 8mm deep. depth=0.008 ensures the skirt clears the rim during carry.
        lid_place_on = place_on(pot, lid, depth=0.008)
        
        # Pick the lid by the knob.
        held_lid, why = pick_for(r, lid, lid_place_on)
        if held_lid is None:
            return s.fail(why)
        
        # Use compliant=True to facilitate the insertion of the skirt into the pot.
        why = put(r, held_lid, lid_place_on, compliant=True)
        if why:
            return s.fail(why)

    return None

