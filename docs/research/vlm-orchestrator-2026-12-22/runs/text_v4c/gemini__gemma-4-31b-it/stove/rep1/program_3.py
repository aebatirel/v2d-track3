from lib4 import *
import numpy as np
import math

class SimplePart:
    """A simple class to mimic a Part object for library helpers."""
    def __init__(self, kind, center, top, radius=0.02, axis=None):
        self.kind = kind
        self.center = np.array(center)
        self.top = top
        self.radius = radius
        self.axis = np.array(axis) if axis is not None else np.array([1.0, 0.0])
        self.length = radius * 2
        self.width = radius * 2
        self.rim = None
        self.handle = None
        self.knob = None
        self.inside = None
        self.disc = None

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    """
    
    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        stove = sc.find('tray') or sc.find('block')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        # Extract Burner, Knob, and Mark from the stove's points
        # They are the parts of the stove that stick up above the top surface.
        P_above = [p for p in stove.P if p[2] > stove.top + 0.002]
        if len(P_above) < 20:
            return s.fail('perception')
            
        # Simple clustering by distance
        clusters = []
        for p in P_above:
            found = False
            for c in clusters:
                if np.linalg.norm(np.array(p[:2]) - np.array(c[0][:2])) < 0.015:
                    c.append(p)
                    found = True
                    break
            if not found:
                clusters.append([p])
        
        if len(clusters) < 3:
            # If we can't find the mark, we might fail.
            return s.fail('perception')
            
        # Identify clusters by size (number of points)
        # Burner (largest), Knob (medium), Mark (smallest)
        clusters.sort(key=len, reverse=True)
        
        burner_pts = clusters[0]
        knob_pts = clusters[1]
        mark_pts = clusters[2]
        
        burner_center = np.mean(burner_pts, axis=0)[:2]
        burner_top = max(p[2] for p in burner_pts)
        
        knob_center = np.mean(knob_pts, axis=0)[:2]
        knob_top = max(p[2] for p in knob_pts)
        
        mark_center = np.mean(mark_pts, axis=0)[:2]
        mark_top = max(p[2] for p in mark_pts)
        
        # Create SimplePart objects for the library helpers
        burner = SimplePart('disc', burner_center, burner_top, radius=0.032)
        knob = SimplePart('block', knob_center, knob_top, radius=0.015)
        mark = SimplePart('disc', mark_center, mark_top, radius=0.003)
        
        s.note(pot=pot.center, burner=burner.center, knob=knob.center, mark=mark.center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Use place_at instead of place_on to avoid DummyPart attribute issues
        dest_pot = place_at(burner.center, z=burner.top)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
            
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn knob to mark
    with step(r, 'turn_knob') as s:
        # Calculate target direction from knob to mark
        target_vec = mark.center - knob.center
        theta_target = math.atan2(target_vec[1], target_vec[0])
        
        # The pointer is part of the knob's grip bar.
        # Grasp the knob using the library's logic
        dest_knob = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, dest_knob)
        if held_knob is None:
            return s.fail(why)
        
        # To align the pointer (along the bar) with the mark, 
        # the gripper pads (perpendicular to the bar) should be at theta_target +/- pi/2.
        # We move the TCP in a small arc to rotate the knob.
        alpha = theta_target + math.pi/2
        R_offset = 0.025 # Offset from center to apply torque
        
        target_tcp_xy = (
            knob.center[0] + R_offset * math.cos(alpha),
            knob.center[1] + R_offset * math.sin(alpha)
        )
        
        # Move the TCP to the target position and orientation to rotate the knob
        # We use move_line to avoid complex paths and ensure we don't hit the stove
        r.move_line(
            (*target_tcp_xy, knob.top + 0.01), 
            topdown_R(alpha), 
            T=3.0
        )
        
        let_go(r, held_knob)

    return None

