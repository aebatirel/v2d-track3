from lib5 import *
import math

def run(r, sk, **options):
    """
    Build a toy bridge:
    1. Identify pillars and plank.
    2. Move the plank aside to clear the workspace.
    3. Position the two pillars at a distance ensuring a >4cm gap.
    4. Place the plank across the top of the pillars.
    """

    def get_bridge_parts(scene):
        """Robustly identify plank and pillars based on geometry rather than 'kind'."""
        all_parts = scene.all()
        if len(all_parts) < 3:
            return None, None
        
        # The plank is significantly longer than the pillars (12-14cm vs ~3cm)
        plank = max(all_parts, key=lambda p: p.length)
        pillars = [p for p in all_parts if p != plank]
        
        # We expect exactly 2 pillars
        if len(pillars) < 2:
            return None, None
            
        return plank, pillars[:2]

    with step(r, 'initial_perception') as s:
        sc = see(r)
        plank, pillars = get_bridge_parts(sc)
        if plank is None or pillars is None:
            return s.fail('perception')
        
        # Estimate pillar height for the final plank placement
        pillar_height = (pillars[0].top + pillars[1].top) / 2.0
        s.note(pillar_height=pillar_height)

    # --- 1. Move plank aside ---
    # Move the plank far enough so it doesn't interfere with pillars or perception.
    with step(r, 'plank_aside') as s:
        aside_place = place_aside(r, plank, dist=0.12)
        if aside_place is None:
            return s.fail('unreachable')
        
        held, why = pick_for(r, plank, aside_place)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, aside_place)
        if why:
            return s.fail(why)

    # --- 2. Place Pillars ---
    # Target layout: Distance = 8cm (0.08m). 
    # Pillars are ~3cm wide, so gap = 8 - 3 = 5cm (> 4cm required).
    # Coordinates are chosen within reachable workspace.
    p1_xy = (0.18, -0.04)
    p2_xy = (0.18, 0.04)

    # Place Pillar 1
    with step(r, 'place_pillar_1') as s:
        sc_p1 = see(r)
        # Re-identify based on current scene to handle misclassification
        plank_curr, pillars_curr = get_bridge_parts(sc_p1)
        if pillars_curr is None:
            # Fallback: find any part that is tall and not the plank
            pill1 = sc_p1.find('block', exclude=[plank_curr] if plank_curr else [])
            if pill1 is None: return s.fail('perception')
        else:
            pill1 = pillars_curr[0]

        dest1 = place_at(p1_xy, z=0.0)
        held, why = pick_for(r, pill1, dest1)
        if held is None:
            return s.fail(why)
        why = put(r, held, dest1)
        if why:
            return s.fail(why)

    # Place Pillar 2
    with step(r, 'place_pillar_2') as s:
        sc_p2 = see(r)
        # Find the pillar that isn't at p1_xy
        all_parts = sc_p2.all()
        pill2 = None
        for p in all_parts:
            # Pillar 2 should be tall and not at the location of Pillar 1
            dist_to_p1 = math.hypot(p.center[0] - p1_xy[0], p.center[1] - p1_xy[1])
            if p.top > 0.03 and dist_to_p1 > 0.05:
                pill2 = p
                break
        
        if pill2 is None:
            return s.fail('perception')

        dest2 = place_at(p2_xy, z=0.0)
        held, why = pick_for(r, pill2, dest2)
        if held is None:
            return s.fail(why)
        why = put(r, held, dest2)
        if why:
            return s.fail(why)

    # --- 3. Place Plank Across ---
    with step(r, 'place_plank') as s:
        sc_final = see(r)
        # Find the plank (longest part, likely the one we moved aside)
        plank_final, _ = get_bridge_parts(sc_final)
        if plank_final is None:
            # Fallback: just the longest part
            all_parts = sc_final.all()
            if not all_parts: return s.fail('perception')
            plank_final = max(all_parts, key=lambda p: p.length)
        
        # Target: middle of pillars, long axis aligned with the bridge (Y-axis)
        plank_xy = (0.18, 0.0)
        plank_az = math.pi / 2 
        
        # Z = pillar_height so that the underside of the plank rests on the tops
        dest_plank = place_at(plank_xy, z=pillar_height, orient=('axis', plank_az))
        
        # Slow descent to prevent tipping the pillars
        dest_plank.descent_speed = 0.01 
        
        held, why = pick_for(r, plank_final, dest_plank)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest_plank)
        if why:
            return s.fail(why)

    return None

