from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Place a pot on a stove burner and turn the knob to a red mark.
    
    Strategy:
    1. Perceive the scene to find the pot, stove, knob, burner, and mark.
    2. Place the pot on the burner.
    3. Grasp the knob's grip bar and rotate it until the pointer aligns with the mark.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        
        # Find the pot (open cylinder)
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
            
        # Find the stove (the large flat slab)
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            stove = max(blocks, key=lambda b: b.length * b.width)
            
        # Identify remaining parts: knob, burner, and mark.
        # We exclude the stove and pot from the search.
        others = [p for p in sc.parts if p != stove and p != pot]
        if len(others) < 3:
            # In some cases, burner or mark might be merged with stove.
            # We look for the knob (tallest) and the others by their size.
            # For now, we expect at least 3 parts (knob, burner, mark).
            # If not found, we might need to use RGB point clustering.
            # However, based on task dimensions, they should be seen as separate blocks/discs.
            return s.fail('perception')
            
        # Knob is the tallest block.
        knob = max(others, key=lambda p: p.top)
        
        # Burner and Mark:
        # Burner is a black disc, 3cm radius (approx 6cm wide).
        # Mark is a red dot, 6mm across.
        remaining = [p for p in others if p != knob]
        # Sort by size (approx area/width).
        remaining = sorted(remaining, key=lambda p: p.radius if p.radius else 0)
        
        # Smallest is the mark, largest of the rest is the burner.
        mark = remaining[0]
        burner = remaining[-1]
        
        s.note(pot_id=pot.id, burner_id=burner.id, knob_id=knob.id, mark_id=mark.id)

    # Step 2: Place the pot on the burner.
    with step(r, 'place_pot') as s:
        # Burner is the base.
        dest_pot = place_on(burner, pot, gap=0.002)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # Step 3: Turn the knob to the mark.
    with step(r, 'turn_knob') as s:
        k_center = knob.center
        m_center = mark.center
        
        # Determine the pointer direction.
        # The grip bar is the long axis of the knob.
        pts_2d = knob.P[:, :2]
        # Simple way to find the principal axis (diameter)
        dists_sq = np.sum((pts_2d[:, None, :] - pts_2d[None, :, :])**2, axis=-1)
        idx1, idx2 = np.unravel_index(np.argmax(dists_sq), dists_sq.shape)
        bar_vec = pts_2d[idx2] - pts_2d[idx1]
        bar_vec /= np.linalg.norm(bar_vec)
        
        # The pointer is at one end of the bar.
        # The pointer starts roughly facing the robot's base (OFF direction).
        # Direction from knob center to robot base.
        v_to_base = -k_center / np.linalg.norm(k_center)
        pointer_vec = bar_vec if np.dot(bar_vec, v_to_base) > 0 else -bar_vec
        
        # Target: vector from knob center to mark.
        target_vec = m_center - k_center
        target_vec /= np.linalg.norm(target_vec)
        
        curr_angle = math.atan2(pointer_vec[1], pointer_vec[0])
        targ_angle = math.atan2(target_vec[1], target_vec[0])
        turn_angle = wrap(targ_angle - curr_angle)
        
        if abs(turn_angle) < 0.05:
            r.log('knob_already_set')
            return None

        # Grasp the knob's grip bar.
        # Offset the grasp slightly from the axis.
        radius = 0.02
        grasp_center = k_center + radius * pointer_vec
        # Grasp azimuth is perpendicular to the pointer.
        grasp_az = math.atan2(pointer_vec[1], pointer_vec[0]) + math.pi / 2.0
        
        # Plan grasp for the bar.
        plan = plan_grasp(r, grasp_center, width=0.03, top=knob.top, az=grasp_az)
        
        grab_ok, why_grab = grab(r, plan)
        if not grab_ok:
            return s.fail(why_grab)
        
        # Rotate the knob.
        start_theta = math.atan2(grasp_center[1] - k_center[1], grasp_center[0] - k_center[0])
        
        def p_fn(u):
            theta = start_theta + u * turn_angle
            return k_center + radius * np.array([math.cos(theta), math.sin(theta)])
            
        def R_fn(u):
            theta = start_theta + u * turn_angle
            # Tangential orientation.
            return topdown_R(theta + math.pi / 2.0)
            
        # Follow circular path.
        r.follow(p_fn, R_fn, T=4.0)
        
        # Release and home.
        r.open(0.05)
        r.home()

    return None

