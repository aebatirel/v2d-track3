from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task Analysis:
    1. Remove the lid from the pot and place it aside on the table.
    2. Lift the pot and put it back down in its original spot.
    3. Pick up the lid and put it back on the pot.

    Engineering Choices:
    - Pot Grasping: 
      The pot's outer diameter (84-108 mm) exceeds the gripper's maximum width (80 mm).
      The library's `pick_for` with `at='auto'` or `at='rim'` fails with 'too_wide' because
      it attempts to grasp the body or rim of the cup.
      Since the pot has a handle, we must specifically target the handle using the 
      lower-level `plan_grasp` and `pick` API.
    - Handle Calculation:
      The handle center is located at `pot.center + (pot.radius + pot.handle.reach / 2) * [cos(az), sin(az)]`.
      The grasp azimuth must be perpendicular to the handle's axis (`az + pi/2`).
    - Reference Point:
      To ensure the `put` action places the pot correctly, we set the grasp's reference 
      point (`ref`) to `pot.center`.
    - Lid Handling:
      The lid is grasped by its knob. `place_on` with `depth=0.008` is used to account 
      for the skirt, and `compliant=True` is used during the final `put` to ensure 
      the skirt slides into the pot despite minor calibration errors.
    """

    # --- Step 1: Remove the lid from the pot ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        # Initial assembly (pot + lid) is perceived as a 'lid' part.
        lid_assembly = sc.find('lid')
        if lid_assembly is None:
            return s.fail('perception_lid_assembly')

        # Find a place to put the lid aside.
        lid_place_aside = place_aside(r, lid_assembly, dist=0.15)
        if lid_place_aside is None:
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

    # Required checkpoint: record lid position after it's set aside.
    r.checkpoint('aside', target=lid_place_aside.xy)

    # --- Step 2: Lift the pot and put it back down ---
    with step(r, 'lift_pot') as s:
        sc = see(r)
        # After lid removal, the open pot is identified as a 'cup'.
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception_pot')
        
        if pot.handle is None:
            return s.fail('no_handle_detected')

        # Calculate handle center for manual grasp
        az = pot.handle.az
        dist = pot.radius + pot.handle.reach / 2
        hx = pot.center[0] + dist * math.cos(az)
        hy = pot.center[1] + dist * math.sin(az)
        
        # Plan a grasp specifically on the handle. 
        # width=0.02 (20mm) is sufficient for the handle bar.
        # az = az + pi/2 to grasp perpendicular to the handle's length.
        # ref = pot.center ensures the held object is centered on the pot.
        grasp = plan_grasp(r, [hx, hy], 0.02, pot.top, ref=pot.center, az=az + math.pi/2)
        
        # Use v2 pick for the specific grasp
        held_pot, why = pick(r, grasp, retries=2)
        if held_pot is None:
            return s.fail(why)
        
        # Define the target as the original center.
        pot_place = place_at(pot.center, z=0.0)
        
        why = put(r, held_pot, pot_place)
        if why:
            return s.fail(why)

    # --- Step 3: Replace the lid on the pot ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        # Find the lid put aside and the pot (which might have shifted slightly).
        lid = sc.find('lid', near=lid_place_aside.xy)
        pot = sc.find('cup')
        if lid is None or pot is None:
            return s.fail('perception_final')

        # Lid's skirt is 8mm deep. depth=0.008 ensures it clears the rim during transport.
        lid_place_on = place_on(pot, lid, depth=0.008)
        
        # Pick the lid by the knob.
        held_lid, why = pick_for(r, lid, lid_place_on)
        if held_lid is None:
            return s.fail(why)
        
        # Use compliant=True to allow the skirt to slide into the pot.
        why = put(r, held_lid, lid_place_on, compliant=True)
        if why:
            return s.fail(why)

    return None
