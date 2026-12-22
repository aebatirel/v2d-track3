from lib3 import *
import numpy as np
import math

def find_handle_grasp(r, pot, place):
    """
    Manually find a grasp for the pot's handle when the body is too wide.
    The pot is a 'cup'. We find the point in its point cloud furthest 
    from the rim center to locate the handle.
    """
    center = np.array(pot.center)
    pts = np.array([p[:2] for p in pot.P])
    dists = np.linalg.norm(pts - center, axis=1)
    furthest_idx = np.argmax(dists)
    handle_xy = pts[furthest_idx]
    
    # The handle axis is the direction from rim center to the handle extremity
    handle_az = math.atan2(handle_xy[1] - center[1], handle_xy[0] - center[0])
    
    # The gripper jaws should be square to the handle axis
    grasp_az = handle_az + math.pi/2
    
    # Plan a top-down grasp on the handle
    # We assume the handle height is roughly half the pot's height.
    grasp_plan = plan_grasp(
        r, 
        handle_xy, 
        width=0.02, 
        top=pot.top / 2, 
        z=0, 
        floor=0, 
        ref=pot.center, 
        az=grasp_az, 
        later=[place]
    )
    return grasp_plan

def run(r, sk, **options):
    """
    Task:
    1. Remove the lid from the pot and place it aside on the table.
    2. Lift the pot and put it back down in the same spot.
    3. Pick up the lid and put it back on the pot.
    """

    # --- Step 1: Remove the lid from the pot ---
    with step(r, 'perceive_lid_assembly') as s:
        sc = see(r)
        # At the start, a pot with its lid is identified as a 'lid'.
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

    # --- Step 2: Lift the pot and put it back down ---
    with step(r, 'perceive_pot') as s:
        sc = see(r)
        # After removing the lid, the pot is identified as a 'cup'.
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception_pot')

    # Define a place for the pot to be put back (its current location).
    pot_place = place_at(pot.center, z=0.0)

    with step(r, 'lift_pot') as s:
        # Attempt the standard pick_for first.
        held_pot, why = pick_for(r, pot, pot_place)
        
        # If pick_for fails because the pot body is too wide (MAX_GRASP_WIDTH=80mm),
        # we manually plan a grasp on the pot's handle.
        if held_pot is None and why == 'unreachable':
            s.note("pick_for failed; attempting manual handle grasp")
            grasp_plan = find_handle_grasp(r, pot, pot_place)
            if grasp_plan is None:
                return s.fail('unreachable_handle')
            
            # Use low-level pick() to execute the handle grasp.
            held_pot = pick(r, grasp_plan)
            why = None if held_pot else 'grasp_miss'

        if held_pot is None:
            return s.fail(why)
        
        # Put the pot back down.
        why = put(r, held_pot, pot_place)
        if why:
            return s.fail(why)

    # --- Step 3: Replace the lid on the pot ---
    with step(r, 'perceive_final') as s:
        sc = see(r)
        # Find the lid (now a separate part) and the pot.
        lid = sc.find('lid', near=lid_place_aside.xy)
        pot = sc.find('cup')
        if lid is None or pot is None:
            return s.fail('perception_final')

    # The lid has a skirt of 8mm depth. The reference point is the plate's underside.
    # We use place_on with depth=0.008 to account for the skirt.
    lid_place_on = place_on(pot, lid, depth=0.008)
    
    with step(r, 'replace_lid') as s:
        # Pick the lid by the knob.
        held_lid, why = pick_for(r, lid, lid_place_on)
        if held_lid is None:
            return s.fail(why)
        
        # Put the lid back onto the pot.
        # Use compliant descent to allow the skirt to slide into the pot.
        why = put(r, held_lid, lid_place_on, compliant=True)
        if why:
            return s.fail(why)

    return None
