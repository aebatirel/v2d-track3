from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Build a toy bridge.
    1. Identify two pillars (tall blocks) and one plank (long flat block).
    2. Move the pillars to a stable distance (center-to-center 9cm) to ensure a clear gap >= 4cm.
    3. Place the plank across the two pillars, ensuring it is level and spans both.
    """

    def identify_parts(scene):
        """Identify pillars and plank by height. Pillars are tall (~4cm), plank is flat (~1cm)."""
        # The plank might be misidentified as a 'tray' or 'block'.
        candidates = scene.all('block') + scene.all('tray')
        if len(candidates) < 3:
            return None, None, None
        
        # Sort by height: tallest two are pillars, shortest is the plank.
        sorted_parts = sorted(candidates, key=lambda p: p.top, reverse=True)
        return sorted_parts[0], sorted_parts[1], sorted_parts[2]

    with step(r, 'initial_perception') as s:
        sc = see(r)
        p1, p2, plank = identify_parts(sc)
        if p1 is None:
            return s.fail('perception')
        
        # Define the bridge axis based on current pillar positions.
        c1 = np.array(p1.center)
        c2 = np.array(p2.center)
        bridge_center = (c1 + c2) / 2.0
        
        axis_vec = c2 - c1
        axis_len = np.linalg.norm(axis_vec)
        if axis_len < 1e-3:
            return s.fail('perception')
        u = axis_vec / axis_len
        
        # Target center-to-center distance: 9 cm.
        # Pillar width is ~3cm, so gap is ~6cm (>= 4cm requirement).
        # Plank length is 12-14cm, so 9cm distance is stable and reachable.
        dist_half = 0.045 
        target_p1 = bridge_center - dist_half * u
        target_p2 = bridge_center + dist_half * u
        
        s.note(bridge_center=bridge_center, axis_az=math.atan2(u[1], u[0]))

    # Move Pillars
    # We use a slow descent speed and relax=True to prevent toppling the light pillars.
    pillars = [p1, p2]
    targets = [target_p1, target_p2]
    for i in range(2):
        with step(r, f'move_pillar_{i}') as s:
            pillar = pillars[i]
            target_pos = targets[i]
            
            dest = place_at(target_pos, z=0.0, descent_speed=0.01)
            
            held, why = pick_for(r, pillar, dest)
            if held is None:
                return s.fail(why)
            
            why = put(r, held, dest, relax=True)
            if why:
                return s.fail(why)

    # Final perception to calculate the exact axis and height.
    with step(r, 'final_perception') as s:
        sc = see(r)
        # Retrieve parts by identity if possible, otherwise use height-based identification.
        p1_now = sc.get(p1)
        p2_now = sc.get(p2)
        plank_now = sc.get(plank)
        
        if p1_now is None or p2_now is None or plank_now is None:
            # Fallback to height identification if IDs are lost.
            p1_now, p2_now, plank_now = identify_parts(sc)
            
        # If parts still aren't found, the task is likely failed (toppled), but we try to recover
        # by using the target positions for the pillars.
        if p1_now is None or p2_now is None:
            s.note(warning='Pillars not seen; using target positions')
            c1_now = target_p1
            c2_now = target_p2
            pillar_height = 0.04 # Typical pillar height
        else:
            c1_now = np.array(p1_now.center)
            c2_now = np.array(p2_now.center)
            pillar_height = (p1_now.top + p2_now.top) / 2.0
        
        if plank_now is None:
            return s.fail('perception')
        
        # Recalculate the actual bridge center and axis from the placed positions.
        actual_bridge_center = (c1_now + c2_now) / 2.0
        u_now = (c2_now - c1_now) / np.linalg.norm(c2_now - c1_now)
        actual_axis_az = math.atan2(u_now[1], u_now[0])
        
        s.note(bridge_center=actual_bridge_center, axis_az=actual_axis_az, pillar_height=pillar_height)

    # Place Plank
    with step(r, 'place_plank') as s:
        # The plank's reference point is its underside.
        # We place it at the height of the pillars' tops.
        dest_plank = place_at(
            actual_bridge_center, 
            z=pillar_height, 
            orient=('axis', actual_axis_az),
            descent_speed=0.005 # Very slow to avoid knocking the pillars over
        )
        
        # Pick the plank for this destination.
        held, why = pick_for(r, plank_now, dest_plank)
        if held is None:
            return s.fail(why)
            
        # Put the plank down across the pillars.
        # relax=True reduces the downward force upon contact.
        why = put(r, held, dest_plank, relax=True)
        if why:
            return s.fail(why)

    # Final check for logging.
    with step(r, 'final_check') as s:
        check_in(r, 'block', place_at(actual_bridge_center, z=pillar_height))
        
    return None
