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
    with step(r, 'perceive_lid') as s:
        sc = see(r)
        # A pot with its lid is identified as a 'lid' by the library.
        lid_assembly = sc.find('lid')
        if lid_assembly is None:
            return s.fail('perception_lid_assembly')

    # Find a place to put the lid aside.
    lid_place_aside = None
    for d in [0.15, 0.12, 0.10]:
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
        # After removing the lid, the pot is identified as a 'cup'.
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception_pot')

    # The pot body is too wide for the gripper (MAX_GRASP_WIDTH = 80mm).
    # We must grasp the handle manually using v2 API because pick_for for 'cup'
    # often defaults to the body/rim and fails with 'too_wide'.
    with step(r, 'lift_pot') as s:
        # Heuristic: the handle is the part of the pot furthest from its centre.
        P = np.array(pot.P)
        C = np.array(pot.center)
        dists = np.linalg.norm(P[:, :2] - C, axis=1)
        furthest_idx = np.argmax(dists)
        furthest_pt = P[furthest_idx][:2]
        handle_az = np.arctan2(furthest_pt[1] - C[1], furthest_pt[0] - C[0])
        
        # Plan a grasp on the handle. 
        # We place the grasp center slightly outside the pot's radius.
        handle_center = C + np.array([np.cos(handle_az), np.sin(handle_az)]) * (pot.radius + 0.03)
        
        # Use plan_grasp (v2) to target the narrow handle.
        # width=0.02 is a safe bet for a hobby arm's parallel gripper on a handle.
        plan = plan_grasp(r, handle_center, width=0.02, top=pot.top, z=0, floor=0)
        
        # Execute the grab.
        held_pot = grab(r, plan)
        if held_pot is None or not check_holding(r, held_pot)['ok']:
            return s.fail('grasp_miss')
        
        # Define a place to put the pot back (its current location).
        pot_place = place_at(pot.center, z=0.0)
        
        # Use the v3 put function, which works with held objects from grab.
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
    # The lid has a skirt of 8mm depth. Reference point is underside of plate.
    lid_place_on = place_on(pot, lid, depth=0.008)
    
    with step(r, 'replace_lid') as s:
        # pick_for targets the knob.
        held_lid, why = pick_for(r, lid, lid_place_on)
        if held_lid is None:
            return s.fail(why)
        
        # Put the lid back onto the pot using compliant descent to allow 
        # the skirt to slide into the pot (handling the radial gap).
        why = put(r, held_lid, lid_place_on, compliant=True)
        if why:
            return s.fail(why)

    return None

