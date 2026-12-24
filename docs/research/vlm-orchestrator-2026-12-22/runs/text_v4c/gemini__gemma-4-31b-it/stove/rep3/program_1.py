from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove knob to the red mark.
    """
    # 1. Perception phase
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Find the pot
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
        
        # Find the stove
        stove = sc.find('tray')
        if stove is None:
            return s.fail('perception')
            
        # Find the burner (black disc on the stove)
        # The burner is a disc and should be the largest disc near the stove center.
        discs = sc.all('disc')
        burner = None
        if discs:
            # Filter discs that are reasonably close to the stove
            nearby_discs = [d for d in discs if np.linalg.norm(np.array(d.center) - np.array(stove.center)) < 0.15]
            if nearby_discs:
                burner = max(nearby_discs, key=lambda d: d.radius)
        
        if burner is None:
            return s.fail('perception')
            
        # Find the knob and the mark
        # Both are likely seen as 'block's. The knob is larger than the mark.
        blocks = sc.all('block')
        if len(blocks) < 2:
            # Fallback: the mark might be very small or a different kind
            all_p = sc.all()
            knob = sc.find('block')
            if knob is None:
                return s.fail('perception')
            others = [p for p in all_p if p != knob and p.kind != 'cup' and p.kind != 'tray' and p != burner]
            if not others:
                return s.fail('perception')
            mark = min(others, key=lambda p: p.radius if p.radius else 0)
        else:
            # The larger block is the knob, the smaller is the mark
            knob = max(blocks, key=lambda b: b.radius)
            mark = min(blocks, key=lambda b: b.radius)
            
        s.note(pot=pot.center, burner=burner.center, knob=knob.center, mark=mark.center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # We place the pot on top of the burner disc.
        # The burner height is 3mm, but it's on a stove of 12-16mm.
        # place_on will use burner.top, which is correct.
        dest = place_on(burner, pot)
        held_pot, why = pick_for(r, pot, dest)
        if held_pot is None:
            return s.fail(why)
            
        why = put(r, held_pot, dest)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        # Determine current pointer azimuth
        # OFF is the direction towards the stove's front edge (nearest the arm base).
        # The stove's normal is the depth axis. The one pointing to base is the front edge.
        front_dir = stove.normal if np.dot(stove.normal, -np.array(stove.center)) > 0 else -stove.normal
        off_az = math.atan2(front_dir[1], front_dir[0])
        
        # The pointer is at one end of the grip bar (knob.axis).
        # We compare both directions of the axis to see which one is closer to OFF.
        az1 = math.atan2(knob.axis[1], knob.axis[0])
        az2 = math.atan2(-knob.axis[1], -knob.axis[0])
        current_az = az1 if abs(wrap(az1 - off_az)) < abs(wrap(az2 - off_az)) else az2
        
        # Target azimuth is the direction from knob center to mark center.
        target_az = math.atan2(mark.center[1] - knob.center[1], mark.center[0] - knob.center[0])
        
        rotation_angle = wrap(target_az - current_az)
        s.note(current_az=current_az, target_az=target_az, rotation=rotation_angle)
        
        # Grasp the knob. We use a simple place_at since we just need to hold it.
        knob_place = place_at(knob.center)
        held_knob, why = pick_for(r, knob, knob_place)
        if held_knob is None:
            return s.fail(why)
            
        # Calculate start and end TCP poses for the rotation
        p_start, R_start = held_knob.tcp_for(knob_place, turn=0)
        
        # Rotate the TCP position around the knob axis
        rel_p = np.array(p_start) - np.array(knob.center)
        cos_a = math.cos(rotation_angle)
        sin_a = math.sin(rotation_angle)
        new_rel_p = np.array([
            rel_p[0] * cos_a - rel_p[1] * sin_a,
            rel_p[0] * sin_a + rel_p[1] * cos_a
        ])
        p_end = np.array(knob.center) + new_rel_p
        
        # Rotate the TCP orientation around Z axis
        R_end = rot(np.array([0, 0, 1]), rotation_angle) @ R_start
        
        # Perform the rotation in several small segments to ensure a smooth arc
        num_segments = 4
        for i in range(1, num_segments + 1):
            frac = i / num_segments
            # Interpolate position linearly (close enough for small arcs) 
            # and rotate orientation.
            p_interp = np.array(p_start) + frac * (p_end - np.array(p_start))
            R_interp = rot(np.array([0, 0, 1]), rotation_angle * frac) @ R_start
            r.move_line(p_interp, R_interp, T=1.0)
            
        # Release the knob and fold away
        let_go(r, held_knob)

    return None
