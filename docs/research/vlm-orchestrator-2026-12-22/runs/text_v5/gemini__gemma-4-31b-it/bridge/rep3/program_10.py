from lib5 import *
import math

def run(r, sk, **options):
    """
    Build a toy bridge:
    1. Identify the plank and two pillars based on geometry (to handle 'lid' misclassification).
    2. Move the plank aside to a reachable distance to clear the bridge construction area.
    3. Position the two pillars at (0.18, -0.04) and (0.18, 0.04).
    4. Place the plank across the pillars at the correct height.
    """

    def get_bridge_parts(sc):
        """
        Identify parts based on geometry.
        Plank: long flat block (length > 10cm).
        Pillars: small blocks (length < 6cm).
        """
        plank = None
        pillars = []
        for p in sc.all():
            if p.length > 0.10:
                plank = p
            elif p.length < 0.06:
                pillars.append(p)
        return plank, pillars

    # --- Phase 1: Initial Perception ---
    with step(r, 'initial_perception') as s:
        sc = see(r)
        plank, pillars = get_bridge_parts(sc)
        if plank is None or len(pillars) < 2:
            return s.fail('perception')
        
        plank_id = plank.id
        pillar_ids = [p.id for p in pillars[:2]]
        s.note(plank_id=plank_id, pillar_ids=pillar_ids)

    # --- Phase 2: Move Plank Aside ---
    # We move the plank to clear the central area (0.18, 0).
    # Use a smaller distance (0.10m) to ensure it remains reachable.
    with step(r, 'plank_aside') as s:
        aside_place = place_aside(r, plank, dist=0.10)
        if aside_place is not None:
            # Use 'mid' grasp for the thin flat plank to avoid slipping.
            held, why = pick_for(r, plank, aside_place, at='mid')
            if held is not None:
                why = put(r, held, aside_place)
                if why:
                    return s.fail(why)
            else:
                # If picking fails, we just try to proceed and hope it's not in the way.
                s.note(pick_failed=why)
        else:
            s.note(aside_place_none=True)

    # --- Phase 3: Place Pillars ---
    # Target Layout: P1 at (0.18, -0.04), P2 at (0.18, 0.04).
    # This ensures a gap of ~5cm (8cm center-to-center minus ~3cm width).
    p1_xy = (0.18, -0.04)
    p2_xy = (0.18, 0.04)

    for i, target_xy in enumerate([p1_xy, p2_xy]):
        with step(r, f'place_pillar_{i+1}') as s:
            sc_curr = see(r)
            # Find a pillar that is not already at the target position.
            pill = None
            for p in sc_curr.all():
                if p.id in pillar_ids:
                    if math.hypot(p.center[0] - target_xy[0], p.center[1] - target_xy[1]) > 0.03:
                        pill = p
                        break
            # Fallback: just take any pillar that is not at target_xy
            if pill is None:
                for p in sc_curr.all():
                    if p.id in pillar_ids:
                        pill = p
                        break
            
            if pill is None:
                return s.fail('perception')

            # Square pillars: orientation isn't critical for success, 
            # but orient=None gives pick_for more flexibility to find a reachable grasp.
            dest = place_at(target_xy, z=0.0, orient=None)
            held, why = pick_for(r, pill, dest, at='mid')
            if held is None:
                return s.fail(why)
            why = put(r, held, dest)
            if why:
                return s.fail(why)

    # --- Phase 4: Place Plank Across ---
    with step(r, 'place_plank') as s:
        sc_final = see(r)
        
        # Identify the pillars again to determine the height.
        curr_pillars = [p for p in sc_final.all() if p.id in pillar_ids]
        if len(curr_pillars) < 2:
            # Fallback to any small blocks if identity was lost.
            curr_pillars = [p for p in sc_final.all() if p.length < 0.06]
            if len(curr_pillars) < 2:
                return s.fail('perception')
        
        # Use the height of the taller pillar as the target.
        z_plank = max(curr_pillars[0].top, curr_pillars[1].top)
        
        # Recover the plank.
        plank_final = None
        for p in sc_final.all():
            if p.id == plank_id:
                plank_final = p
                break
        if plank_final is None:
            # Fallback: find any long part.
            for p in sc_final.all():
                if p.length > 0.10:
                    plank_final = p
                    break
        if plank_final is None:
            return s.fail('perception')
        
        # Target: bridge center (0.18, 0.0), long axis along Y (az = pi/2).
        plank_xy = (0.18, 0.0)
        plank_az = math.pi / 2 
        
        dest_plank = place_at(plank_xy, z=z_plank, orient=('axis', plank_az))
        # Slow descent to prevent toppling the pillars.
        dest_plank.descent_speed = 0.005
        
        held, why = pick_for(r, plank_final, dest_plank, at='mid')
        if held is None:
            return s.fail(why)
        
        # Use relax=True and compliant=True to let the plank settle stably on the pillars.
        why = put(r, held, dest_plank, relax=True, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

# ACTION: TEST
