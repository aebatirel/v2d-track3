from lib4 import *
import numpy as np
import math

class FakePart:
    """A simple class to mimic a Part object for library helpers like place_on."""
    def __init__(self, center, radius, top, kind='disc'):
        self.center = np.array(center)
        self.radius = radius
        self.top = top
        self.kind = kind
        self.axis = np.array([1.0, 0.0])

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove knob to the red mark.
    """
    # 1. Perception Phase
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Identify the pot and stove
        pot = sc.find('cup')
        stove = sc.find('tray')
        if pot is None or stove is None:
            return s.fail('perception')
        
        P = np.array(sc.P)
        rgb = np.array(sc.rgb)
        if len(rgb) == 0:
            return s.fail('perception')
            
        # To avoid picking up colors from the pot or other objects, 
        # we constrain the search for burner, knob, and mark to the stove area.
        stove_center = np.array(stove.center)
        max_dim = max(stove.length if stove.length else 0.2, stove.width if stove.width else 0.2)
        mask_stove = np.linalg.norm(P[:, :2] - stove_center, axis=1) < (max_dim / 2 + 0.02)
        
        # Burner: a black disc. Looking for it as a 'disc' first.
        burner_part = sc.find('disc')
        if burner_part is None:
            # Fallback: find the largest black cluster on the stove
            mask_burner = (rgb[:, 0] < 70) & (rgb[:, 1] < 70) & (rgb[:, 2] < 70) & mask_stove
            if np.any(mask_burner):
                burner_center = np.mean(P[mask_burner][:, :2], axis=0)
                burner_fake = FakePart(center=burner_center, radius=0.032, top=stove.top + 0.003)
            else:
                return s.fail('perception')
        else:
            burner_fake = burner_part
        
        # Mark: a red dot on the stove top
        mask_mark = (rgb[:, 0] > 140) & (rgb[:, 1] < 110) & (rgb[:, 2] < 110) & mask_stove
        if np.any(mask_mark):
            mark_center = np.mean(P[mask_mark][:, :2], axis=0)
        else:
            return s.fail('perception')
            
        # Knob: dark grey base and white pointer
        mask_white = (rgb[:, 0] > 180) & (rgb[:, 1] > 180) & (rgb[:, 2] > 180) & mask_stove
        if np.any(mask_white):
            pointer_center = np.mean(P[mask_white][:, :2], axis=0)
        else:
            return s.fail('perception')
            
        # The knob axis is the center of the dark grey base.
        # We find the dark grey area near the pointer but not the burner.
        mask_dark = (rgb[:, 0] < 120) & (rgb[:, 1] < 120) & (rgb[:, 2] < 120) & mask_stove
        # Exclude points near the burner
        b_center = np.array(burner_fake.center)
        b_radius = burner_fake.radius
        dist_to_burner = np.linalg.norm(P[:, :2] - b_center, axis=1)
        mask_knob_base = mask_dark & (dist_to_burner > b_radius * 0.8)
        
        if np.any(mask_knob_base):
            knob_center = np.mean(P[mask_knob_base][:, :2], axis=0)
        else:
            return s.fail('perception')
            
        s.note(burner=burner_fake.center, mark=mark_center, knob=knob_center, pointer=pointer_center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        dest = place_on(burner_fake, pot)
        held_pot, why = pick_for(r, pot, dest)
        if held_pot is None:
            return s.fail(why)
            
        why = put(r, held_pot, dest)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        # Calculate rotation angle
        current_az = math.atan2(pointer_center[1] - knob_center[1], pointer_center[0] - knob_center[0])
        target_az = math.atan2(mark_center[1] - knob_center[1], mark_center[0] - knob_center[0])
        rotation_angle = wrap(target_az - current_az)
        s.note(current_az=current_az, target_az=target_az, rotation=rotation_angle)
        
        # Grasp the knob using low-level plan_grasp
        knob_place = place_at(knob_center, z=stove.top)
        # Grip bar is ~12-15mm tall, base is 6mm. Grab at ~10mm above stove.
        plan = plan_grasp(r, center=knob_center, width=0.035, top=stove.top + 0.01, az=None)
        held_knob = grab(r, plan)
        if held_knob is None:
            return s.fail('grasp_miss')
        
        # Calculate trajectory for rotation
        p_start, R_start = held_knob.tcp_for(knob_place, turn=0)
        rel_p = np.array(p_start) - np.array(knob_center)
        
        # Rotate in segments to ensure smooth motion and avoid singularities
        num_segments = 8
        for i in range(1, num_segments + 1):
            angle_frac = rotation_angle * (i / num_segments)
            cos_f, sin_f = math.cos(angle_frac), math.sin(angle_frac)
            
            # Rotate the TCP position around the knob axis (Z)
            p_interp = np.array(knob_center) + np.array([
                rel_p[0] * cos_f - rel_p[1] * sin_f,
                rel_p[0] * sin_f + rel_p[1] * cos_f,
                rel_p[2]
            ])
            
            # Rotate the TCP orientation around the Z axis
            R_interp = rot(np.array([0, 0, 1]), angle_frac) @ R_start
            r.move_line(p_interp, R_interp, T=0.4)
            
        let_go(r, held_knob)

    return None

ACTION: TEST
