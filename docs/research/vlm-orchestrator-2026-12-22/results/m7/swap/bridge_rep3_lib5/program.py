from lib5 import *
import math

def run(r, sk, **options):
    """
    Build a toy bridge:
    1. Identify the plank and two pillars based on geometry (to handle 'lid' misclassification).
    2. Move the plank to a safe temporary location to clear the construction area.
    3. Position the two pillars at (0.18, -0.05) and (0.18, 0.05).
    4. Place the plank across the pillars.
    """

    def identify_parts(sc):
        """
        Identify parts based on size rather than kind.
        Plank: the longest part (length ~12-14cm).
        Pillars: the small blocks (length ~3-5cm).
        """
        parts = sc.all()
        if not parts:
            return None, []
        
        # Plank is the part with the largest length (must be > 10cm)
        plank = max(parts, key=lambda p: p.length)
        if plank.length < 0.10:
            plank = None
            
        # Pillars are parts that are small (length < 7cm) and not the plank
        pillars = [p for p in parts if p.length < 0.07 and p != plank]
        
        return plank, pillars

    # --- Phase 1: Initial Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        plank, pillars = identify_parts(sc)
        if plank is None or len(pillars) < 2:
            return s.fail('perception')
        
        plank_id = plank.id
        pillar_ids = [p.id for p in pillars[:2]]
        s.note(plank_id=plank_id, pillar_ids=pillar_ids)

    # --- Phase 2: Move Plank Aside ---
    # Move the plank to a clear, reachable area to avoid collisions.
    # Coordinates (0.12, 0.12) are generally clear and reachable for this arm.
    with step(r, 'plank_aside') as s:
        safe_xy = (0.12, 0.12)
        aside_place = place_at(safe_xy, z=0.0)
        
        # Pick the plank. Use 'mid' to ensure a stable grasp on the flat block.
        held, why = pick_for(r, plank, aside_place, at='mid')
        if held is None:
            # If we can't move the plank, we might still succeed if it's not blocking,
            # but we log it.
            s.note(pick_failed=why)
        else:
            why = put(r, held, aside_place)
            if why:
                return s.fail(why)

    # --- Phase 3: Place Pillars ---
    # Targets: P1 at (0.18, -0.05), P2 at (0.18, 0.05).
    # Gap = 0.10m - pillar_width (~0.03m) = 0.07m (7cm), which is > 4cm.
    p1_xy = (0.18, -0.05)
    p2_xy = (0.18, 0.05)
    pillar_targets = [p1_xy, p2_xy]

    for i, target_xy in enumerate(pillar_targets):
        with step(r, f'place_pillar_{i+1}') as s:
            sc_curr = see(r)
            # Find the corresponding pillar by ID if possible, otherwise any small block.
            pill = None
            if i < len(pillar_ids):
                pill = sc_curr.get(next((p for p in pillars if p.id == pillar_ids[i]), None))
            
            if pill is None:
                # Fallback: find any pillar that isn't already at a target.
                for p in sc_curr.all():
                    if p.length < 0.07:
                        # Check if it's already near any target
                        is_at_target = any(math.hypot(p.center[0]-tx[0], p.center[1]-tx[1]) < 0.03 
                                           for tx in pillar_targets)
                        if not is_at_target:
                            pill = p
                            break
            
            if pill is None:
                return s.fail('perception')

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
        
        # Recover the plank.
        plank_final = None
        for p in sc_final.all():
            if p.id == plank_id:
                plank_final = p
                break
        if plank_final is None:
            # Fallback to longest part.
            parts = sc_final.all()
            if parts:
                plank_final = max(parts, key=lambda p: p.length)
                if plank_final.length < 0.10:
                    plank_final = None
        
        if plank_final is None:
            return s.fail('perception')
        
        # Determine the height from the pillars.
        # We use a fixed height of 0.04m as a default, but try to find actual pillars.
        pillar_tops = [p.top for p in sc_final.all() if p.length < 0.07]
        z_plank = max(pillar_tops) if pillar_tops else 0.04
        
        # Target: centered at (0.18, 0.0), oriented along Y axis (az = pi/2).
        plank_xy = (0.18, 0.0)
        plank_az = math.pi / 2 
        
        dest_plank = place_at(plank_xy, z=z_plank, orient=('axis', plank_az))
        # Slow descent to prevent toppling pillars.
        dest_plank.descent_speed = 0.01
        
        held, why = pick_for(r, plank_final, dest_plank, at='mid')
        if held is None:
            return s.fail(why)
        
        # Use relax=True and compliant=True to allow the plank to settle on the pillars.
        why = put(r, held, dest_plank, relax=True, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

# ACTION: TEST
