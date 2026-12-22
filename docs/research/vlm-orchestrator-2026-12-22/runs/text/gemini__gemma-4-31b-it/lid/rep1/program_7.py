from lib3 import *

def run(r, sk, **options):
    """
    Task: Take the lid off a pot, set it aside, and put it back.
    - Lid reference point: middle of the plate's underside.
    - Lid skirt depth: 8mm (0.008m).
    - Lid plate thickness: 4mm (0.004m).
    - Lid rests on its skirt when on the table: reference point is at 8mm.
    """
    # Constants
    SKIRT_DEPTH = 0.008
    LID_REST_Z = 0.008  # Plate underside height when lid is on table (standing on skirt)
    
    # --- Phase 1: Remove the lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Store the pot's position (initial lid center) to find the pot later
        initial_lid_pos = lid.center
        
        # The reference point is the plate's underside. 
        # The plate's top is lid.knob['base_top']; plate is 4mm thick.
        ref_z_on_pot = lid.knob['base_top'] - 0.004
        
        # Distance requirement: centre > 2 * pot_radius + 6mm.
        # We use lid.plate_r as a proxy for pot_radius.
        min_dist_req = 2 * lid.plate_r + 0.007
        
        # Try a range of distances to find a reachable spot.
        dest_aside = None
        # Try minimum required first to keep it within reach if the pot is far.
        for dist in [min_dist_req, 0.115, 0.12, 0.10]:
            # Ensure we don't go below the hard requirement.
            actual_dist = max(dist, min_dist_req)
            dest_aside = place_aside(r, lid, dist=actual_dist, z=LID_REST_Z, scene=sc, clear_r=0.01)
            if dest_aside is not None:
                break
        
        if dest_aside is None:
            return s.fail('unreachable')

        # Pick the lid. Use the reference height when seated on the pot.
        held, why = pick_for(r, lid, dest_aside, ref_z=ref_z_on_pot)
        if held is None:
            return s.fail(why)

        # Put the lid down on the table.
        why = put(r, held, dest_aside)
        if why:
            return s.fail(why)

    # Required checkpoint: Lid center target xy.
    r.checkpoint('aside', target=dest_aside.xy)

    # --- Phase 2: Put the lid back ---
    with step(r, 'replace_lid') as s:
        # Explicitly home the robot to ensure the arm is out of the camera's view.
        r.home()
        sc = see(r)
        
        # Find the pot (seen as 'cup' now). Use original position to be robust.
        pot = sc.find('cup', near=initial_lid_pos, within=0.05)
        if pot is None:
            pot = sc.find('cup')
            if pot is None:
                return s.fail('perception')

        # Find the lid near the aside spot. 
        # We search for any part (lid or block) near the target.
        lid_part = sc.find(near=dest_aside.xy, within=0.06, exclude=(pot,))
        if lid_part is None:
            # Final attempt: look for anything in the area.
            lid_part = sc.find('block', near=dest_aside.xy, within=0.06)
            if lid_part is None:
                return s.fail('perception')

        # Goal: Put lid back on pot.
        # Reference point (plate underside) goes to pot.top.
        # depth: how far the part extends below its reference point (the skirt).
        dest_on = place_on(pot, lid_part, depth=SKIRT_DEPTH)

        # Pick the lid from the table. 
        # Use track_max=None because the lid is held by its knob and hangs.
        held, why = pick_for(r, lid_part, dest_on, ref_z=LID_REST_Z, track_max=None)
        if held is None:
            return s.fail(why)

        # Put the lid back.
        # compliant=True allows the skirt to slide into the pot.
        # Lower descent speed to minimize pot movement.
        why = put(r, held, dest_on, compliant=True, descent_speed=0.01)
        if why:
            return s.fail(why)

    return None
