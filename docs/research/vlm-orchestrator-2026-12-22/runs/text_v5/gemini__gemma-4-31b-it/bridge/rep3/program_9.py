from lib5 import *
import math

def run(r, sk, **options):
    """
    Build a toy bridge:
    1. Robustly identify the plank and two pillars.
    2. Move the plank aside to clear the workspace and prevent occlusion.
    3. Position the two pillars at (0.18, -0.04) and (0.18, 0.04).
    4. Place the plank across the top of the pillars.
    """

    def get_bridge_parts(sc):
        """
        Identify parts based on geometry.
        Plank: length > 10cm.
        Pillars: length < 6cm.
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
    # Move the plank far away (dist=0.20) to ensure it doesn't occlude pillars 
    # or interfere with the bridge construction area.
    with step(r, 'plank_aside') as s:
        aside_place = place_aside(r, plank, dist=0.20)
        if aside_place is None:
            return s.fail('unreachable')
        
        # Use 'mid' grasp for the thin flat plank.
        held, why = pick_for(r, plank, aside_place, at='mid')
        if held is None:
            return s.fail(why)
        
        why = put(r, held, aside_place)
        if why:
            return s.fail(why)

    # --- Phase 3: Place Pillars ---
    # Target Layout: P1 at (0.18, -0.04), P2 at (0.18, 0.04).
    # Gap = 8cm - ~3cm = 5cm (> 4cm requirement).
    p1_xy = (0.18, -0.04)
    p2_xy = (0.18, 0.04)

    # Place Pillar 1
    with step(r, 'place_pillar_1') as s:
        sc_p1 = see(r)
        # Find any pillar that is not already at P1.
        pill1 = None
        for p in sc_p1.all():
            if p.id in pillar_ids:
                if math.hypot(p.center[0] - p1_xy[0], p.center[1] - p1_xy[1]) > 0.04:
                    pill1 = p
                    break
        # Fallback: if all are close, just take any seen pillar from the original set.
        if pill1 is None:
            for p in sc_p1.all():
                if p.id in pillar_ids:
                    pill1 = p
                    break
        
        if pill1 is None:
            return s.fail('perception')

        # orient=('faces', 0) aligns a face normal to the X-axis.
        dest1 = place_at(p1_xy, z=0.0, orient=('faces', 0))
        held, why = pick_for(r, pill1, dest1, at='mid')
        if held is None:
            return s.fail(why)
        why = put(r, held, dest1)
        if why:
            return s.fail(why)

    # Place Pillar 2
    with step(r, 'place_pillar_2') as s:
        sc_p2 = see(r)
        # Find a pillar that is not at P1.
        pill2 = None
        for p in sc_p2.all():
            if p.id in pillar_ids:
                if math.hypot(p.center[0] - p1_xy[0], p.center[1] - p1_xy[1]) > 0.04:
                    pill2 = p
                    break
        
        if pill2 is None:
            return s.fail('perception')

        dest2 = place_at(p2_xy, z=0.0, orient=('faces', 0))
        held, why = pick_for(r, pill2, dest2, at='mid')
        if held is None:
            return s.fail(why)
        why = put(r, held, dest2)
        if why:
            return s.fail(why)

    # --- Phase 4: Place Plank Across ---
    with step(r, 'place_plank') as s:
        sc_final = see(r)
        
        # Recover the pillars to find the target height.
        curr_pillars = [p for p in sc_final.all() if p.id in pillar_ids]
        if len(curr_pillars) < 2:
            # If a pillar is missing, attempt to find any two small blocks.
            curr_pillars = [p for p in sc_final.all() if p.length < 0.06]
            if len(curr_pillars) < 2:
                return s.fail('perception')
        
        # Target height: the maximum of the two pillars.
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
        # Slow descent and relax=True/compliant=True to prevent toppling.
        dest_plank.descent_speed = 0.005
        
        held, why = pick_for(r, plank_final, dest_plank, at='mid')
        if held is None:
            return s.fail(why)
        
        # Use compliant=True to let the plank slide slightly into a stable position.
        why = put(r, held, dest_plank, relax=True, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

# ACTION: TEST
