from lib3 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Follow the person's actions in the video.
    1. Remove the lid from the pot and place it aside on the table.
    2. Lift the pot (by the handle) and put it back down in the same spot.
    3. Pick up the lid and put it back on the pot.
    """

    # Step 1: Remove the lid from the pot.
    with step(r, 'perceive_start') as s:
        sc = see(r)
        # At the start, the pot with its lid is identified as a 'lid' by the library.
        lid_assembly = sc.find('lid')
        if lid_assembly is None:
            return s.fail('perception_lid_assembly')

    # Find a place to put the lid aside.
    lid_place_aside = None
    for d in [0.1, 0.15, 0.08, 0.12]:
        lid_place_aside = place_aside(r, lid_assembly, dist=d)
        if lid_place_aside:
            break
    
    if lid_place_aside is None:
        return 'unreachable'

    with step(r, 'remove_lid') as s:
        # pick_for targets the knob of the lid.
        held_lid, why = pick_for(r, lid_assembly, lid_place_aside)
        if held_lid is None:
            return s.fail(why)
        
        # Put the lid on the table.
        why = put(r, held_lid, lid_place_aside)
        if why:
            return s.fail(why)

    # Required checkpoint: the lid is set down and will be picked up later.
    r.checkpoint('aside', target=lid_place_aside.xy)

    # Step 2: Lift the pot and put it back down.
    with step(r, 'perceive_pot') as s:
        sc = see(r)
        # After removing the lid, the pot is now identified as a 'cup'.
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception_pot')
        
        # The pot body is too wide (radius 42-54mm -> diameter 84-108mm) 
        # for the gripper (MAX_GRASP_WIDTH = 80mm). 
        # We MUST grasp the handle.
        # If the library didn't detect the handle correctly, we manually identify it.
        # We use P[:, :2] to avoid the broadcasting error between 3D points and 2D center.
        P = np.array(pot.P)
        C = np.array(pot.center)
        dists = np.linalg.norm(P[:, :2] - C, axis=1)
        furthest_pt = P[np.argmax(dists)][:2]
        handle_az = np.arctan2(furthest_pt[1] - C[1], furthest_pt[0] - C[0])
        # Inject handle info so pick_for knows the grasp target.
        pot.handle = {'az': handle_az, 'reach': 0.08}
        s.note(f"Injected handle az: {handle_az:.2f}")

    # Define a place to put the pot back (its current location).
    pot_place = place_at(pot.center, z=0.0)
    
    with step(r, 'lift_pot') as s:
        # With the handle info, pick_for will plan a grasp square to the handle.
        # We try 'mid' as the handle is typically grasped in the middle.
        held_pot, why = pick_for(r, pot, pot_place, at='mid')
        if held_pot is None:
            # Fallback to 'auto' if 'mid' fails.
            held_pot, why = pick_for(r, pot, pot_place, at='auto')
            if held_pot is None:
                return s.fail(why)
        
        # Put it back in the same position.
        why = put(r, held_pot, pot_place)
        if why:
            return s.fail(why)

    # Step 3: Replace the lid on the pot.
    with step(r, 'perceive_final') as s:
        sc = see(r)
        lid = sc.find('lid')
        pot = sc.find('cup')
        if lid is None or pot is None:
            return s.fail('perception_final')

    # Plan to place the lid back on the pot.
    # The lid has a skirt of 8mm depth, so we use depth=0.008.
    lid_place_on = place_on(pot, lid, depth=0.008)
    
    with step(r, 'replace_lid') as s:
        held_lid, why = pick_for(r, lid, lid_place_on)
        if held_lid is None:
            return s.fail(why)
        
        # Put the lid back onto the pot using compliant descent to allow the skirt to slide in.
        # This helps handle the 3mm radial gap and 20deg lean of the skirt.
        why = put(r, held_lid, lid_place_on, compliant=True)
        if why:
            return s.fail(why)

    return None

