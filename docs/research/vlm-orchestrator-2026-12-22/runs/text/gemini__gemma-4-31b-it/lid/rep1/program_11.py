from lib3 import *

def run(r, sk, **options):
    """
    Task: Take the lid off a pot by its knob, set it aside, and put it back.
    
    - Lid reference point: middle of the plate's underside.
    - Lid skirt depth: 8mm (0.008m).
    - Lid plate thickness: 4mm (0.004m).
    - Lid rests on its skirt when on the table: reference point (plate underside) is at 8mm.
    """
    # Constants
    SKIRT_DEPTH = 0.008
    LID_REST_Z = 0.008  # Plate underside height when lid is on table (standing on skirt)
    PLATE_THICKNESS = 0.004
    
    # --- Phase 1: Remove the lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Initial pot position for later retrieval if the pot moves.
        initial_pot_pos = lid.center
        
        # The reference point is the plate's underside. 
        # lid.knob['base_top'] is the top of the plate.
        ref_z_on_pot = lid.knob['base_top'] - PLATE_THICKNESS
        
        # Scoring requirement: center distance > 2 * pot_radius + 6mm.
        # Pot outer radius is approx lid.radius - 3mm.
        # Req: 2 * (lid.radius - 0.003) + 0.006 = 2 * lid.radius.
        min_dist_req = 2 * lid.radius + 0.006
        
        # We try a few different distances to find a spot that is not just 
        # reachable by the robot, but also compatible with the pick grasp.
        # Note: pick_for will execute the pick, so if it fails, it returns the part to start.
        held = None
        final_dest_aside = None
        
        # Distances to try: prioritize safer reachability ranges for the SO-101.
        for dist in [min_dist_req + 0.01, 0.12, 0.10, 0.15]:
            dest_aside = place_aside(r, lid, dist=dist, z=LID_REST_Z, scene=sc, clear_r=0.01)
            if dest_aside is None:
                continue
            
            held, why = pick_for(r, lid, dest_aside, ref_z=ref_z_on_pot)
            if held is not None:
                final_dest_aside = dest_aside
                break
            else:
                # If pick_for failed, the part is put back. Log and try next distance.
                s.note(f"pick_for failed for dist {dist}: {why}")

        if held is None:
            return s.fail('unreachable')

        # Put the lid down on the table.
        why = put(r, held, final_dest_aside)
        if why:
            return s.fail(why)

    # Required checkpoint: Lid center target xy.
    r.checkpoint('aside', target=final_dest_aside.xy)

    # --- Phase 2: Put the lid back ---
    with step(r, 'replace_lid') as s:
        # Home to clear the view for the next look.
        r.home()
        sc = see(r)
        
        # The pot is now seen as a 'cup' (open rim).
        # We look near the initial position first, then anywhere.
        pot = sc.find('cup', near=initial_pot_pos, within=0.06)
        if pot is None:
            pot = sc.find('cup')
            if pot is None:
                return s.fail('perception')

        # The lid on the table might be seen as a 'lid' or a 'block'.
        # Look near where we put it.
        lid_part = sc.find('lid', near=final_dest_aside.xy, within=0.06)
        if lid_part is None:
            lid_part = sc.find('block', near=final_dest_aside.xy, within=0.06)
            if lid_part is None:
                # Final attempt: find any part near the target that isn't the pot.
                lid_part = sc.find(near=final_dest_aside.xy, within=0.08, exclude=(pot,))
                if lid_part is None:
                    return s.fail('perception')

        # Target: Put lid back on pot.
        # Reference point (plate underside) goes to pot.top.
        # depth=SKIRT_DEPTH tells the library the part extends below the reference point.
        dest_on = place_on(pot, lid_part, depth=SKIRT_DEPTH, descent_speed=0.01)

        # Pick the lid from the table. 
        # Use track_max=None because the lid is held by the knob and hangs.
        held, why = pick_for(r, lid_part, dest_on, ref_z=LID_REST_Z, track_max=None)
        if held is None:
            return s.fail(why)

        # Put the lid back.
        # compliant=True allows the skirt to slide into the pot without pushing the pot.
        why = put(r, held, dest_on, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

