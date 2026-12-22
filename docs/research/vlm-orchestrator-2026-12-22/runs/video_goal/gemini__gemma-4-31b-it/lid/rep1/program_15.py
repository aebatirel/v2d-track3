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
    - Lid Handling: Grasped by its knob. Since the lid has a skirt (8mm deep), 
      we use `place_on` with `depth=0.008` to ensure the carry height is 
      calculated from the bottom of the skirt, avoiding collisions.
    - Pot Grasping: The pot's diameter (84-108mm) exceeds the gripper's 
      max width (80mm). We must grasp the handle.
    - Handle Detection: The library's `see` function may sometimes fail to 
      populate `pot.handle`. We implement a fallback that analyzes the point 
      cloud (`pot.P`) to find the azimuth of the handle by looking for points 
      that extend significantly beyond the pot's radius.
    - Pot Placement: The pot is lifted and put back at its original center.
    - Final Assembly: `compliant=True` is used when placing the lid back 
      onto the pot to allow the skirt to slide into the pot despite 
      small calibration errors.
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
        
        # Handle Detection Fallback
        # API says pot.handle is (az, reach) or None. 
        # Based on trace, it might be a dict or missing.
        handle_az = None
        if hasattr(pot, 'handle') and pot.handle is not None:
            # Handle might be a dict or an object.
            if isinstance(pot.handle, dict):
                handle_az = pot.handle.get('az')
            else:
                handle_az = getattr(pot.handle, 'az', None)

        # Fallback: find handle by analyzing the point cloud
        if handle_az is None:
            # The handle consists of points further from the center than the outer radius.
            pts = np.array(pot.P)
            center = np.array(pot.center)
            dists = np.linalg.norm(pts[:, :2] - center, axis=1)
            # Points more than 5mm beyond the radius are likely handle points.
            handle_mask = dists > (pot.radius + 0.005)
            if np.any(handle_mask):
                handle_pts = pts[handle_mask, :2] - center
                # Average the angles of the handle points.
                angles = np.arctan2(handle_pts[:, 1], handle_pts[:, 0])
                # Use circular mean to avoid issues with -pi/pi wrap.
                handle_az = np.arctan2(np.mean(np.sin(angles)), np.mean(np.cos(angles)))
            else:
                return s.fail('handle_not_found')

        # Calculate handle center for manual grasp.
        # The handle extends from the outer wall. We estimate the grasp center.
        # pot.radius is the outer radius. We go slightly beyond it.
        reach_est = 0.02 
        hx = pot.center[0] + (pot.radius + reach_est/2) * math.cos(handle_az)
        hy = pot.center[1] + (pot.radius + reach_est/2) * math.sin(handle_az)
        
        # Plan a grasp on the handle. 
        # Azimuth: jaws should be perpendicular to the handle's axis.
        grasp = plan_grasp(r, [hx, hy], 0.025, pot.top, ref=pot.center, az=handle_az + math.pi/2)
        
        # Use v2 pick for the specific handle grasp.
        held_pot, why = pick(r, grasp, retries=2)
        if held_pot is None:
            return s.fail(why)
        
        # Put the pot back in its original center.
        pot_place = place_at(pot.center, z=0.0)
        why = put(r, held_pot, pot_place)
        if why:
            return s.fail(why)

    # --- Step 3: Replace the lid on the pot ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        # Find the lid put aside and the pot.
        lid = sc.find('lid', near=lid_place_aside.xy)
        pot = sc.find('cup')
        if lid is None or pot is None:
            return s.fail('perception_final')

        # Lid's skirt is 8mm deep. depth=0.008 ensures it clears the rim during transport.
        # We place it on the pot's rim.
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
