from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the chest lid by its knob.
    2. Put the cube into the chest.
    3. Close the chest lid.
    
    Key insight: The knob is smooth and can turn in the jaws. We can move the TCP 
    along the lid's rotation arc using r.move_line without needing to pitch the wrist.
    """

    # --- Setup and Perception ---
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')

    # Calculate hinge geometry
    # Lid.normal is the unit vector across the long side (depth axis).
    # The hinge is the edge farthest from the base.
    norm = lid.normal
    if norm is None:
        # Fallback: the vector from base to lid center
        norm = lid.center / np.linalg.norm(lid.center)
    else:
        # Ensure norm points away from the base (towards the hinge)
        if np.dot(norm, lid.center) < 0:
            norm = -norm
    
    # Hinge XY is at the back edge.
    # lid.width is the depth of the chest.
    hinge_xy = lid.center + norm * (lid.width / 2)
    # Hinge Z is at the top of the chest walls.
    hinge_z = lid.top
    
    # Distance from hinge to knob in XY
    knob_xy = lid.knob.center
    L = np.linalg.norm(knob_xy - hinge_xy)

    # --- Phase 1: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Pick the knob. Use a simple place_at as the target.
        dest_knob = place_at(knob_xy, z=0)
        held, why = pick_for(r, lid, dest_knob)
        if held is None:
            return s.fail(why)

        # Grab azimuth for top-down wrist orientation
        az = held.plan.info['az']
        R_top = topdown_R(az)

        # Define the arc to move the knob: shut (0) to open (pi/2)
        # P(theta) = hinge + cos(theta)*dist_vector + sin(theta)*height_vector
        dist_vec = knob_xy - hinge_xy
        angles = [0.0, np.pi/4, np.pi/2]
        for theta in angles:
            target_pos = np.r_[hinge_xy + np.cos(theta) * dist_vec, 
                                hinge_z + np.sin(theta) * L]
            # We move the TCP along the arc. Because the ball is smooth, 
            # the lid rotates about the hinge and the ball rotates in the jaws.
            r.move_line(target_pos, R_top, T=1.5)

        # Release the knob
        curr_pos = held.where(r)
        put_place = place_at(curr_pos[:2], z=curr_pos[2])
        why_put = put(r, held, put_place)
        if why_put:
            return s.fail(why_put)

    # --- Phase 2: Put Cube in Chest ---
    with step(r, 'put_cube') as s:
        sc = see(r)
        # After opening, the chest interior should be seen as a 'tray'
        chest = sc.find('tray')
        cube = sc.find('block') # Find the cube again
        
        if chest is None or cube is None:
            return s.fail('perception')

        # Place cube inside the chest.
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
        # Find the lid again. If the ID is preserved, we use it.
        lid_now = sc.get(lid.id)
        if lid_now is None:
            # If not seen as a 'lid', it might be a 'block' now that it's tilted.
            blocks = sc.all(kind='block')
            if not blocks: return s.fail('perception')
            # The lid is the largest block remaining.
            lid_now = sorted(blocks, key=lambda b: b.length * b.width, reverse=True)[0]

        # We need the current knob position.
        # If it's still identified as a 'lid', we have the knob.
        # Otherwise, we estimate the knob position based on the lid's center 
        # and the fact that it's open (approx pi/2).
        if lid_now.kind == 'lid':
            knob_xy_now = lid_now.knob.center
        else:
            # Estimate knob pos at theta=pi/2: hinge_xy + cos(pi/2)*dist_vec
            knob_xy_now = hinge_xy 

        dest_knob = place_at(knob_xy_now, z=0)
        held, why = pick_for(r, lid_now, dest_knob)
        if held is None:
            return s.fail(why)

        az = held.plan.info['az']
        R_top = topdown_R(az)

        # Define the arc to move the knob back: open (pi/2) to shut (0)
        dist_vec = knob_xy - hinge_xy
        angles = [np.pi/2, np.pi/4, 0.0]
        for theta in angles:
            target_pos = np.r_[hinge_xy + np.cos(theta) * dist_vec, 
                                hinge_z + np.sin(theta) * L]
            r.move_line(target_pos, R_top, T=1.5)

        # Release the knob
        curr_pos = held.where(r)
        put_place = place_at(curr_pos[:2], z=curr_pos[2])
        why_put = put(r, held, put_place)
        if why_put:
            return s.fail(why_put)

    return None

