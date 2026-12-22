from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task:
    1. Remove the lid from the pot and place it aside on the table.
    2. Lift the pot and put it back down in the same spot.
    3. Pick up the lid and put it back on the pot.
    
    Constraint: The pot is too wide for a rim grasp (84-108mm vs MAX_GRASP_WIDTH=80mm).
    We must grasp the pot by its handle.
    """

    # --- Step 1: Remove the lid from the pot ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        # At the start, a pot with its lid is identified as a 'lid'.
        lid_assembly = sc.find('lid')
        if lid_assembly is None:
            return s.fail('perception_lid_assembly')

        # Find a place to put the lid aside. 
        # 15cm is generally a safe distance for this workspace.
        lid_place_aside = place_aside(r, lid_assembly, dist=0.15)
        if lid_place_aside is None:
            # Try a slightly smaller distance if 0.15 fails
            lid_place_aside = place_aside(r, lid_assembly, dist=0.12)
            if lid_place_aside is None:
                return s.fail('unreachable_aside')

        # The lid is held by its knob. pick_for handles this well for 'lid' types.
        # The reference point is the plate underside, which sits on the pot.
        # We don't provide ref_z and let pick_for's defaults or logic handle it.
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
    with step(r, 'lift_pot') as s:
        sc = see(r)
        # After removing the lid, the open pot is identified as a 'cup'.
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception_pot')

        # Define a place for the pot to be put back (its current location).
        pot_place = place_at(pot.center, z=0.0)

        # Handle parameters: use library detection or fallback to manual point analysis.
        if pot.handle is not None:
            h_az = pot.handle.az
            h_reach = pot.handle.reach
        else:
            # Manual handle detection: the handle extends furthest from the center.
            pts = np.array(pot.P)
            center = np.array(pot.center)
            # Important: pts is (N, 3), center is (2,). Subtract only x, y.
            dists = np.linalg.norm(pts[:, :2] - center, axis=1)
            max_idx = np.argmax(dists)
            tip = pts[max_idx, :2]
            h_az = math.atan2(tip[1] - center[1], tip[0] - center[0])
            h_reach = np.max(dists) - pot.radius
            r.log("manual_handle_detected", az=h_az, reach=h_reach)

        # Calculate grasp center on the handle (midway between outer wall and tip).
        handle_xy = np.array(pot.center) + np.array([math.cos(h_az), math.sin(h_az)]) * (pot.radius + h_reach/2)
        # Grasp azimuth is perpendicular to the handle axis to grip the width.
        grasp_az = h_az + math.pi/2
        
        # Use plan_grasp for the handle specifically because pick_for's rim logic
        # would fail due to the pot's width (> 80mm).
        grasp_plan = plan_grasp(
            r, 
            handle_xy, 
            width=0.02, 
            top=pot.top, 
            z=0.0, 
            floor=0.0, 
            ref=pot.center, 
            az=grasp_az, 
            later=[pot_place]
        )
        
        if grasp_plan is None:
            return s.fail('unreachable_handle')
        
        held_pot = pick(r, grasp_plan)
        if held_pot is None:
            return s.fail('grasp_miss_pot')
        
        # Put the pot back down at its original position.
        why = put(r, held_pot, pot_place)
        if why:
            return s.fail(why)

    # --- Step 3: Replace the lid on the pot ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        # Find the lid (now a separate part) and the pot.
        lid = sc.find('lid', near=lid_place_aside.xy)
        pot = sc.find('cup')
        if lid is None or pot is None:
            return s.fail('perception_final')

        # The lid has a skirt of 8mm depth. 
        # Use place_on with depth=0.008 to account for the skirt insertion.
        lid_place_on = place_on(pot, lid, depth=0.008)
        
        # Pick the lid by the knob.
        held_lid, why = pick_for(r, lid, lid_place_on)
        if held_lid is None:
            return s.fail(why)
        
        # Put the lid back onto the pot.
        # compliant=True allows the skirt to slide into the pot if there is a small lateral offset.
        why = put(r, held_lid, lid_place_on, compliant=True)
        if why:
            return s.fail(why)

    return None
