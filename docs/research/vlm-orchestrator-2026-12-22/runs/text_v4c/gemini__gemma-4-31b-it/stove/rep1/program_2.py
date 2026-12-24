from lib4 import *
import numpy as np
import math

class DummyPart:
    """A simple class to mimic a Part object for pick_for and place_on."""
    def __init__(self, kind, center, top, radius=0.02, length=0.04, width=0.02, axis=None):
        self.kind = kind
        self.center = center
        self.top = top
        self.radius = radius
        self.length = length
        self.width = width
        self.axis = axis if axis is not None else np.array([1.0, 0.0])

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the knob to the red mark.
    - Pot: Kind 'cup'
    - Stove: Kind 'tray'
    - Burner, Mark, Knob: Extracted from stove's points if not seen as separate parts.
    """

    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        pot = sc.find('cup')
        stove = sc.find('tray')
        
        if pot is None or stove is None:
            return s.fail('perception')
        
        # Try to find burner, mark, and knob as separate parts first
        # Based on task, Burner is a black disc, Mark a red dot, Knob a grey block/disc.
        # Since they are on the stove, see() might merge them into the tray.
        discs = sc.all('disc')
        # Filter discs that are NOT the stove (stove is a tray)
        # In the practice logs, only tray and cup were seen.
        
        burner = None
        mark = None
        knob = None
        
        # Fallback: Extract from stove.P
        # The stove is a flat slab. Anything significantly above stove.top is our target.
        P_above = [p for p in stove.P if p[2] > stove.top + 0.002]
        
        if len(P_above) < 20:
            return s.fail('perception')

        # Simple distance-based clustering to separate Knob, Burner, and Mark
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
        
        if len(clusters) < 2:
            return s.fail('perception')

        # The knob is the highest object.
        # Burner is the largest remaining cluster.
        # Mark is the smallest.
        
        # Sort clusters by height of their highest point
        clusters.sort(key=lambda c: max(p[2] for p in c), reverse=True)
        knob_pts = clusters[0]
        knob_center = np.mean(knob_pts, axis=0)[:2]
        knob_top = max(p[2] for p in knob_pts)
        
        remaining = clusters[1:]
        if len(remaining) >= 2:
            # Sort remaining by number of points to distinguish burner from mark
            remaining.sort(key=len, reverse=True)
            burner_pts = remaining[0]
            mark_pts = remaining[1]
            burner_center = np.mean(burner_pts, axis=0)[:2]
            burner_top = max(p[2] for p in burner_pts)
            mark_center = np.mean(mark_pts, axis=0)[:2]
            mark_top = max(p[2] for p in mark_pts)
        else:
            # Only one other object seen; probably the burner. Mark might be too small.
            # We can't finish without the mark, but we'll try.
            return s.fail('perception')

        # Create DummyPart objects so library helpers (place_on, pick_for) work
        burner = DummyPart('disc', burner_center, burner_top)
        mark = DummyPart('disc', mark_center, mark_top)
        
        # For the knob, calculate the long axis of the grip bar
        knob_pts_arr = np.array(knob_pts)
        centered_pts = knob_pts_arr[:, :2] - knob_center
        # Simple PCA for axis
        cov = np.cov(centered_pts.T)
        eigvals, eigvecs = np.linalg.eigh(cov)
        knob_axis = eigvecs[:, 1] # Principal component
        knob = DummyPart('block', knob_center, knob_top, axis=knob_axis)

        s.note(pot=pot.center, burner=burner.center, mark=mark.center, knob=knob.center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        dest_pot = place_on(burner, pot)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
            
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn knob to mark
    with step(r, 'turn_knob') as s:
        # We grasp the knob by its grip bar.
        # The pointer is at one end of the grip bar.
        # We want the pointer (grip bar axis) to align with the vector from knob to mark.
        
        target_vec = np.array(mark.center) - np.array(knob.center)
        theta_target = math.atan2(target_vec[1], target_vec[0])
        
        # reference place for pick_for
        dest_knob = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, dest_knob)
        if held_knob is None:
            return s.fail(why)
        
        # To align the grip bar with theta_target, we must align the jaws (perpendicular)
        # to theta_target +/- pi/2.
        # Given the pointer starts near OFF (towards base), we move the TCP to the target.
        
        alpha = theta_target + math.pi/2
        R_offset = 0.03 # 3 cm offset from center to apply torque
        
        target_tcp_xy = (
            knob.center[0] + R_offset * math.cos(alpha),
            knob.center[1] + R_offset * math.sin(alpha)
        )
        
        # Turn the knob
        r.move_line(
            (*target_tcp_xy, knob.top), 
            topdown_R(alpha), 
            T=3.0
        )
        
        let_go(r, held_knob)

    return None

