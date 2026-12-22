from lib3 import *

def run(r, sk, **options):
    """
    Task: Take the lid off a pot, set it aside, and put it back.
    - Lid reference point: middle of the plate's underside.
    - Lid skirt depth: 8mm (0.008m).
    - Lid plate thickness: 4mm (0.004m).
    """
    # Constants
    SKIRT_DEPTH = 0.008
    LID_REST_Z = 0.008  # Reference point height when lid is on table (on its skirt)
    ASIDE_DIST = 0.25    # Safe distance to avoid pot movement/collision

    # --- Phase 1: Remove the lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        pot = sc.find('cup')
        
        if lid is None:
            return s.fail('perception')
        
        # Determine the reference point height when seated on the pot.
        # The reference point (plate underside) is at the top of the pot's wall.
        if pot is not None:
            pot_top = pot.top
            pot_center = pot.center
        else:
            # Fallback: Use the lid's geometry if the pot is occluded.
            # lid.knob['base_top'] is the top of the plate; plate is 4mm thick.
            pot_top = lid.knob['base_top'] - 0.004
            pot_center = lid.center
            s.note(note="pot_not_found_using_fallback")

        # Define where to put the lid aside.
        dest_aside = place_aside(r, lid, dist=ASIDE_DIST, z=LID_REST_Z)
        if dest_aside is None:
            return s.fail('unreachable')

        # Pick the lid. The ref_z is the plate's underside height when on the pot.
        held, why = pick_for(r, lid, dest_aside, ref_z=pot_top)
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
        # Look again to update the pot's position (it might have shifted).
        sc = see(r)
        lid = sc.find('lid', near=dest_aside.xy)
        pot = sc.find('cup')

        if lid is None or pot is None:
            return s.fail('perception')

        # Goal: Put lid on pot.
        # Depth is the distance from the reference point to the bottom of the skirt.
        dest_on = place_on(pot, lid, depth=SKIRT_DEPTH)

        # Pick the lid from the table.
        # Reference point (plate underside) is at LID_REST_Z (8mm).
        held, why = pick_for(r, lid, dest_on, ref_z=LID_REST_Z)
        if held is None:
            return s.fail(why)

        # Put the lid back. compliant=True allows the skirt to slide into the pot.
        why = put(r, held, dest_on, compliant=True)
        if why:
            return s.fail(why)

    return None
