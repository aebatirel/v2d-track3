from lib3 import *

def run(r, sk, **options):
    """
    Task: Take the lid off a pot, set it aside, and put it back.
    - The lid has a knob, a plate (reference point: underside), and a skirt (8mm deep).
    - The pot is a cup.
    """
    # Fixed constraints and geometry
    SKIRT_DEPTH = 0.008
    # The skirt leans 20 degrees inward, so its vertical height when resting is 8mm * cos(20 deg)
    LID_REST_Z = SKIRT_DEPTH * 0.9397  # approx 0.0075 m
    # Distance to set the lid aside (must be > 2 * pot_radius + 6mm)
    # Pot radius is 42-54mm, so > 114mm. 25cm is safe.
    ASIDE_DIST = 0.25 

    # --- Phase 1: Remove the lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        pot = sc.find('cup')
        
        if lid is None:
            return s.fail('perception')
        
        # The pot might be occluded by the lid in some views, but we need its top for ref_z.
        # If pot is not found, we estimate the top from the lid's plate.
        # lid.knob.base_top is the top of the plate; plate is 4mm thick.
        if pot is None:
            # Note: If the pot is totally missing from perception, we use a fallback
            # Based on the lid's current height.
            pot_top = lid.knob.base_top - 0.004
            pot_center = lid.center
        else:
            pot_top = pot.top
            pot_center = pot.center

        # Place for the lid on the table.
        # z is the height of the reference point (plate underside).
        dest_aside = place_aside(r, lid, dist=ASIDE_DIST, z=LID_REST_Z)
        if dest_aside is None:
            return s.fail('unreachable')

        # Pick the lid from the pot. 
        # ref_z is the height of the plate underside when seated on the pot.
        held, why = pick_for(r, lid, dest_aside, ref_z=pot_top)
        if held is None:
            return s.fail(why)

        # Put the lid aside.
        why = put(r, held, dest_aside)
        if why:
            return s.fail(why)

    # Required checkpoint for the scorer.
    # target is the xy where we meant to put the lid's centre.
    r.checkpoint('aside', target=dest_aside.xy)

    # --- Phase 2: Put the lid back ---
    with step(r, 'replace_lid') as s:
        # Look again as the pot might have moved slightly.
        sc = see(r)
        lid = sc.find('lid', near=dest_aside.xy)
        pot = sc.find('cup')

        if lid is None or pot is None:
            return s.fail('perception')

        # Goal: plate underside (ref point) at pot.top. 
        # Depth is the part extending below the ref point (the skirt).
        dest_on = place_on(pot, lid, depth=SKIRT_DEPTH)

        # Pick the lid from the table.
        # ref_z is the height of the plate underside when resting on the table.
        held, why = pick_for(r, lid, dest_on, ref_z=LID_REST_Z)
        if held is None:
            return s.fail(why)

        # Put the lid back on the pot.
        # compliant=True helps the skirt slide into the pot.
        why = put(r, held, dest_on, compliant=True)
        if why:
            return s.fail(why)

    return None

