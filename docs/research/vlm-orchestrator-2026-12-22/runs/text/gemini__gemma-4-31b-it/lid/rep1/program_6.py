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
    LID_REST_Z = 0.008  # Reference point (plate underside) height when lid is on table (standing on skirt)
    
    # Maximum possible required distance: 2 * max_pot_radius + 6mm
    # max_pot_radius = 54mm -> 2 * 0.054 + 0.006 = 0.114m.
    # We use a value slightly above this to ensure the 'aside' requirement is met.
    MIN_ASIDE_DIST = 0.115

    # --- Phase 1: Remove the lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Store the pot's position to avoid perception errors if other cups are present.
        initial_lid_pos = lid.center
        
        # When lid is on the pot, the assembly is seen as a 'lid'.
        # The reference point is the plate's underside.
        # lid.knob['base_top'] is the top of the plate; plate is 4mm thick.
        ref_z_on_pot = lid.knob['base_top'] - 0.004
        
        # Try a sequence of distances for place_aside to ensure reachability.
        # We start with the smallest safe distance to maximize reachability for distant pots.
        dest_aside = None
        for dist in [MIN_ASIDE_DIST, 0.12, 0.13, 0.116]:
            dest_aside = place_aside(r, lid, dist=dist, z=LID_REST_Z, scene=sc, clear_r=0.02)
            if dest_aside is not None:
                break
        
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
        # Look again to update the pot's position and find the lid.
        sc = see(r)
        
        # Find the pot (seen as 'cup' now). We use the initial position to be robust
        # against other containers in the scene.
        pot = sc.find('cup', near=initial_lid_pos, within=0.05)
        if pot is None:
            # Fallback: try any cup if the nearest one wasn't found.
            pot = sc.find('cup')
            if pot is None:
                return s.fail('perception')

        # Find the lid near the aside spot. 
        # We search for any part near the target that isn't the pot.
        lid_part = sc.find(near=dest_aside.xy, within=0.06, exclude=(pot,))
        if lid_part is None:
            return s.fail('perception')

        # Goal: Put lid back on pot.
        # Reference point (plate underside) goes to pot.top.
        # depth is how far the part extends below its reference point (the skirt).
        dest_on = place_on(pot, lid_part, depth=SKIRT_DEPTH)

        # Pick the lid from the table. 
        # Use track_max=None because the lid is held by its knob and hangs.
        held, why = pick_for(r, lid_part, dest_on, ref_z=LID_REST_Z, track_max=None)
        if held is None:
            return s.fail(why)

        # Put the lid back.
        # compliant=True allows the skirt to slide into the pot despite small alignment errors.
        why = put(r, held, dest_on, compliant=True)
        if why:
            return s.fail(why)

    return None

