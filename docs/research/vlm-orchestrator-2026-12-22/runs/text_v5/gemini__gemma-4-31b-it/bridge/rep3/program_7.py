from lib5 import *
import math

def run(r, sk, **options):
    """
    Build a toy bridge:
    1. Identify pillars and plank based on length.
    2. Move the plank aside to clear the workspace.
    3. Position the two pillars at a distance that ensures a >4cm gap and easy spanning.
    4. Place the plank across the top of the pillars.
    """

    def find_bridge_parts(scene):
        """
        Identify parts based on geometry. The plank is the longest, 
        the pillars are the other two.
        """
        all_parts = scene.all()
        if len(all_parts) < 3:
            return None, None
        
        # Sort by length descending: index 0 is the plank, 1 and 2 are pillars.
        sorted_parts = sorted(all_parts, key=lambda p: p.length, reverse=True)
        plank = sorted_parts[0]
        pillars = sorted_parts[1:3]
        
        return plank, pillars

    # --- Phase 1: Initial Perception ---
    with step(r, 'initial_perception') as s:
        sc = see(r)
        plank, pillars = find_bridge_parts(sc)
        if plank is None or pillars is None:
            return s.fail('perception')
        
        # Use the average height of the pillars for the final plank placement.
        pillar_height = (pillars[0].top + pillars[1].top) / 2.0
        s.note(pillar_height=pillar_height)

    # --- Phase 2: Move Plank Aside ---
    # Clear the workspace so the robot can place pillars without collision.
    with step(r, 'plank_aside') as s:
        # place_aside handles reachability and finding a free spot.
        aside_place = place_aside(r, plank, dist=0.12)
        if aside_place is None:
            return s.fail('unreachable')
        
        held, why = pick_for(r, plank, aside_place)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, aside_place)
        if why:
            return s.fail(why)

    # --- Phase 3: Place Pillars ---
    # target layout: Pillars at x=0.18, y = +/- 0.04m.
    # Center-to-center distance = 8cm. 
    # Pillars are ~3cm wide, so gap = 8 - 3 = 5cm (> 4cm required).
    p1_xy = (0.18, -0.04)
    p2_xy = (0.18, 0.04)

    # Place Pillar 1
    with step(r, 'place_pillar_1') as s:
        sc_p1 = see(r)
        plank_curr, pillars_curr = find_bridge_parts(sc_p1)
        if pillars_curr is None:
            return s.fail('perception')
        pill1 = pillars_curr[0]

        # Align faces of the pillar square to the axes to ensure stability.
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
        plank_curr, pillars_curr = find_bridge_parts(sc_p2)
        if pillars_curr is None:
            return s.fail('perception')
        
        # Identify the pillar that is not already at the first location.
        pill2 = None
        for p in pillars_curr:
            if math.hypot(p.center[0] - p1_xy[0], p.center[1] - p1_xy[1]) > 0.05:
                pill2 = p
                break
        
        if pill2 is None:
            # Fallback: pick the first one if we can't distinguish (shouldn't happen)
            pill2 = pillars_curr[0]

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
        plank_final, _ = find_bridge_parts(sc_final)
        if plank_final is None:
            return s.fail('perception')
        
        # Target: middle of pillars, long axis aligned with the bridge (Y-axis).
        plank_xy = (0.18, 0.0)
        plank_az = math.pi / 2 
        
        # z = pillar_height places the underside of the plank on top of the pillars.
        # We use a very slow descent and relax=True to prevent toppling the light pillars.
        dest_plank = place_at(plank_xy, z=pillar_height, orient=('axis', plank_az))
        dest_plank.descent_speed = 0.01 
        
        held, why = pick_for(r, plank_final, dest_plank)
        if held is None:
            return s.fail(why)
        
        # put(relax=True) tells the arm to stop pushing if it meets resistance.
        why = put(r, held, dest_plank, relax=True)
        if why:
            return s.fail(why)

    return None

# ACTION: TEST
