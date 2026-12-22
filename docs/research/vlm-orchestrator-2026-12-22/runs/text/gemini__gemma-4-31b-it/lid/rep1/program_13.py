from lib3 import *

def run(r, sk, **options):
    """
    Task: Take the lid off a pot by its knob, set it aside, and put it back.
    
    - Lid reference point: middle of the plate's underside.
    - Lid skirt depth: 8mm (0.008m).
    - Lid plate thickness: 4mm (0.004m).
    - Lid rests on its skirt when on the table: reference point is at 8mm.
    """
    # Constants
    SKIRT_DEPTH = 0.008
    LID_REST_Z = 0.008  # Plate underside height when lid is on table
    PLATE_THICKNESS = 0.004
    
    # --- Phase 1: Remove the lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Store initial pot position for later retrieval
        initial_pot_pos = lid.center
        
        # Reference point (plate underside) height when on pot
        # lid.knob['base_top'] is the top surface of the plate.
        ref_z_on_pot = lid.knob['base_top'] - PLATE_THICKNESS
        
        # Scoring requirement: distance > 2 * pot_radius + 6mm.
        min_dist_req = 2 * lid.radius + 0.006
        
        held = None
        final_dest_aside = None
        
        # Try a few distances to ensure reachability for both pick and put
        for dist in [min_dist_req + 0.01, 0.12, 0.10, 0.15]:
            dest_aside = place_aside(r, lid, dist=dist, z=LID_REST_Z, scene=sc, clear_r=0.01)
            if dest_aside is None:
                continue
            
            held, why = pick_for(r, lid, dest_aside, ref_z=ref_z_on_pot)
            if held is not None:
                final_dest_aside = dest_aside
                break
            else:
                s.note(msg=f"pick_for failed for dist {dist}: {why}")

        if held is None:
            return s.fail('unreachable')

        why = put(r, held, final_dest_aside)
        if why:
            return s.fail(why)

    # Required checkpoint: Lid center target xy.
    r.checkpoint('aside', target=final_dest_aside.xy)

    # --- Phase 2: Put the lid back ---
    with step(r, 'replace_lid') as s:
        r.home()
        sc = see(r)
        
        # 1. Find the pot
        pot = sc.find('cup', near=initial_pot_pos, within=0.06)
        if pot is None:
            pot = sc.find('cup')
        
        # 2. Find the lid
        # Try finding as 'lid', then search for any part near the target that isn't the pot.
        lid_part = sc.find('lid', near=final_dest_aside.xy, within=0.06)
        if lid_part is None:
            lid_part = sc.find(near=final_dest_aside.xy, within=0.10, exclude=(pot,))
        
        # If either pot or lid are missing, refresh the scene and try again.
        if pot is None or lid_part is None:
            s.note(msg="Pot or lid missing from initial look, retrying see...")
            sc = see(r)
            pot = sc.find('cup', near=initial_pot_pos, within=0.06) or sc.find('cup')
            lid_part = sc.find('lid', near=final_dest_aside.xy, within=0.06)
            if lid_part is None:
                lid_part = sc.find(near=final_dest_aside.xy, within=0.10, exclude=(pot,))
            
            if pot is None or lid_part is None:
                return s.fail('perception')

        # Define placement on the pot. 
        # depth=SKIRT_DEPTH ensures the carry height is safe. 
        # The reference point (underside) will go to pot.top.
        dest_on = place_on(pot, lid_part, depth=SKIRT_DEPTH, descent_speed=0.01)

        # 3. Pick the lid
        # The lid may be misidentified as a 'cup'. In that case, the default rim-grasp 
        # is too wide. We try different 'at' heights to find a valid grasp.
        held = None
        why = None
        for at_val in ['auto', 'top', 'mid']:
            held, why = pick_for(r, lid_part, dest_on, ref_z=LID_REST_Z, track_max=None, at=at_val)
            if held is not None:
                break
            s.note(msg=f"pick_for failed with at={at_val}: {why}")

        if held is None:
            return s.fail(why if why else 'unreachable')

        # 4. Put it back onto the pot
        # Use compliant=True to slide the skirt into the pot without moving it.
        why = put(r, held, dest_on, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None
