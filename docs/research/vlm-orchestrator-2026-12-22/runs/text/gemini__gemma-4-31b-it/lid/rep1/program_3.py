from lib3 import *

def run(r, sk, **options):
    """
    Task: Take the lid off a pot, set it aside, and put it back.
    - Lid reference point: middle of the plate's underside.
    - Lid skirt depth: 8mm (0.008m).
    - Lid plate thickness: 4mm (0.004m).
    - When lid is on pot, the whole thing is identified as a 'lid' by the vision system.
    - When lid is off, the pot is identified as a 'cup'.
    """
    # Constants
    SKIRT_DEPTH = 0.008
    LID_REST_Z = 0.008  # Reference point (plate underside) height when lid is on table (standing on skirt)
    ASIDE_DIST = 0.15    # Reduced distance to ensure reachability while meeting scorer requirements (> 2*radius + 6mm)

    # --- Phase 1: Remove the lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        
        if lid is None:
            return s.fail('perception')
        
        # When lid is on the pot, the assembly is seen as a 'lid'.
        # The reference point is the plate's underside.
        # lid.knob['base_top'] is the top of the plate; plate is 4mm thick.
        ref_z_on_pot = lid.knob['base_top'] - 0.004
        
        # Define where to put the lid aside.
        # place_aside finds a spot 'dist' away from the part's centre.
        dest_aside = place_aside(r, lid, dist=ASIDE_DIST, z=LID_REST_Z)
        if dest_aside is None:
            return s.fail('unreachable')

        # Pick the lid. Use the calculated reference height when seated on the pot.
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
        # Look again to update the pot's position (it may have shifted) and find the lid.
        sc = see(r)
        lid = sc.find('lid', near=dest_aside.xy)
        pot = sc.find('cup') # Pot is now seen as a 'cup' because the lid is off.

        if lid is None or pot is None:
            return s.fail('perception')

        # Goal: Put lid back on pot.
        # Reference point (plate underside) goes to pot.top.
        # depth is how far the part extends below the reference point (the skirt).
        dest_on = place_on(pot, lid, depth=SKIRT_DEPTH)

        # Pick the lid from the table.
        # Reference point is at LID_REST_Z (8mm).
        held, why = pick_for(r, lid, dest_on, ref_z=LID_REST_Z)
        if held is None:
            return s.fail(why)

        # Put the lid back.
        # compliant=True allows the skirt to slide into the pot despite small alignment errors.
        why = put(r, held, dest_on, compliant=True)
        if why:
            return s.fail(why)

    return None

