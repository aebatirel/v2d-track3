from lib5 import *
import math

def run(r, sk, **options):
    """
    Build a toy bridge:
    1. Identify pillars and plank based on length.
    2. Move the plank aside to clear the workspace.
    3. Position the two pillars at a distance that ensures a >4cm gap.
    4. Place the plank across the top of the pillars with a cautious descent.
    """

    def find_bridge_parts(scene):
        """
        Robustly identify parts based on geometry:
        - Plank: the only part with length > 10cm.
        - Pillars: parts with length < 6cm.
        """
        all_parts = scene.all()
        plank = None
        pillars = []
        for p in all_parts:
            if p.length > 0.10:
                plank = p
            elif p.length < 0.06:
                pillars.append(p)
        
        # Ensure we found enough parts
        if plank is None or len(pillars) < 2:
            return None, None
        
        return plank, pillars[:2]

    # --- Phase 1: Initial Perception ---
    with step(r, 'initial_perception') as s:
        sc = see(r)
        plank, pillars = find_bridge_parts(sc)
        if plank is None or pillars is None:
            return s.fail('perception')
        
        # Store IDs for tracking
        plank_id = plank.id
        pillar_ids = [p.id for p in pillars]
        s.note(plank_id=plank_id, pillar_ids=pillar_ids)

    # --- Phase 2: Move Plank Aside ---
    with step(r, 'plank_aside') as s:
        # Use a wider distance to ensure it doesn't interfere with the bridge area.
        aside_place = place_aside(r, plank, dist=0.15)
        if aside_place is None:
            return s.fail('unreachable')
        
        # Use at='mid' for the plank to improve grasp stability on a thin flat part.
        held, why = pick_for(r, plank, aside_place, at='mid')
        if held is None:
            return s.fail(why)
        
        why = put(r, held, aside_place)
        if why:
            return s.fail(why)

    # --- Phase 3: Place Pillars ---
    # Target layout: Pillars at x=0.18, y = +/- 0.04m.
    # Distance = 8cm; Pillars width ~3cm -> Gap ~5cm (> 4cm required).
    p1_xy = (0.18, -0.04)
    p2_xy = (0.18, 0.04)

    # Place Pillar 1
    with step(r, 'place_pillar_1') as s:
        sc_p1 = see(r)
        # Find the pillar that isn't yet at p1_xy.
        pill1 = None
        for p in sc_p1.all():
            if p.id in pillar_ids and math.hypot(p.center[0]-p1_xy[0], p.center[1]-p1_xy[1]) > 0.05:
                pill1 = p
                break
        if pill1 is None:
            # Fallback: just take any pillar not at the target.
            pill1 = sc_p1.find('block', near=p1_xy, within=0.3) 
            # Since we have IDs, use those if available.
            for pid in pillar_ids:
                p = sc_p1.get(None) # dummy to trigger ID check if needed, but we use sc_p1.all()
        
        # Redo pillar search from IDs for reliability
        pill1 = None
        for p in sc_p1.all():
            if p.id in pillar_ids:
                pill1 = p
                break
        
        if pill1 is None:
            return s.fail('perception')

        dest1 = place_at(p1_xy, z=0.0, orient=('faces', 0))
        held, why = pick_for(r, pill1, dest1)
        if held is None:
            return s.fail(why)
        why = put(r, held, dest1)
        if why:
            return s.fail(why)

    # Place Pillar 2
    with step(r, 'place_pillar_2') as s:
        sc_p2 = see(r)
        # Find the pillar that is NOT at p1_xy.
        pill2 = None
        for p in sc_p2.all():
            if p.id in pillar_ids and math.hypot(p.center[0]-p1_xy[0], p.center[1]-p1_xy[1]) > 0.03:
                pill2 = p
                break
        
        if pill2 is None:
            return s.fail('perception')

        dest2 = place_at(p2_xy, z=0.0, orient=('faces', 0))
        held, why = pick_for(r, pill2, dest2)
        if held is None:
            return s.fail(why)
        why = put(r, held, dest2)
        if why:
            return s.fail(why)

    # --- Phase 4: Place Plank Across ---
    with step(r, 'place_plank') as s:
        sc_final = see(r)
        # Identify current pillars to get their exact top heights.
        curr_pillars = [p for p in sc_final.all() if p.id in pillar_ids]
        if len(curr_pillars) < 2:
            return s.fail('perception')
        
        # Use the maximum height of the two pillars to avoid toppling the shorter one.
        # We subtract a tiny bit to ensure it actually rests on both.
        z_plank = max(curr_pillars[0].top, curr_pillars[1].top) - 0.002
        
        # Find the plank again.
        plank_final = None
        for p in sc_final.all():
            if p.id == plank_id:
                plank_final = p
                break
        if plank_final is None:
            return s.fail('perception')
        
        # Target: center of the bridge, long axis along Y.
        plank_xy = (0.18, 0.0)
        plank_az = math.pi / 2 
        
        dest_plank = place_at(plank_xy, z=z_plank, orient=('axis', plank_az))
        dest_plank.descent_speed = 0.008 # Very slow descent to minimize toppling force.
        
        # Pick the plank using 'mid' for better stability.
        held, why = pick_for(r, plank_final, dest_plank, at='mid')
        if held is None:
            return s.fail(why)
        
        # Use relax=True to stop the arm if it hits the pillar early.
        why = put(r, held, dest_plank, relax=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

# ACTION: TEST
