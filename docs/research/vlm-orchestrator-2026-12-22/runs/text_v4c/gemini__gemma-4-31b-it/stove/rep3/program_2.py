from lib4 import *
import numpy as np
import math

class FakePart:
    """A simple class to mimic a Part object for library helpers like place_on."""
    def __init__(self, center, radius, top, kind='disc'):
        self.center = center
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
        
        # Use point cloud and colors to find burner, mark, and knob
        # sc.P and sc.rgb are expected to be numpy-like arrays
        P = np.array(sc.P)
        rgb = np.array(sc.rgb)
        
        if len(rgb) == 0:
            return s.fail('perception')
            
        # Mark (Red dot)
        mask_mark = (rgb[:, 0] > 150) & (rgb[:, 1] < 100) & (rgb[:, 2] < 100)
        mark_center = np.mean(P[mask_mark, :2], axis=0) if np.any(mask_mark) else None
        
        # Burner (Black disc)
        mask_burner = (rgb[:, 0] < 60) & (rgb[:, 1] < 60) & (rgb[:, 2] < 60)
        burner_center = np.mean(P[mask_burner, :2], axis=0) if np.any(mask_burner) else None
        
        # Knob (Dark grey base and white pointer)
        mask_all_dark = (rgb[:, 0] < 120) & (rgb[:, 1] < 120) & (rgb[:, 2] < 120)
        mask_knob_base = mask_all_dark & ~mask_burner
        knob_center = np.mean(P[mask_knob_base, :2], axis=0) if np.any(mask_knob_base) else None
        
        mask_pointer = (rgb[:, 0] > 200) & (rgb[:, 1] > 200) & (rgb[:, 2] > 200)
        pointer_center = np.mean(P[mask_pointer, :2], axis=0) if np.any(mask_pointer) else None
        
        if burner_center is None or mark_center is None or knob_center is None or pointer_center is None:
            return s.fail('perception')
            
        s.note(burner=burner_center, mark=mark_center, knob=knob_center, pointer=pointer_center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Create a fake burner part to use place_on
        burner_fake = FakePart(center=burner_center, radius=0.032, top=stove.top + 0.003)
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
        # Current pointer direction: from knob center to pointer center
        current_az = math.atan2(pointer_center[1] - knob_center[1], pointer_center[0] - knob_center[0])
        # Target direction: from knob center to mark center
        target_az = math.atan2(mark_center[1] - knob_center[1], mark_center[0] - knob_center[0])
        
        rotation_angle = wrap(target_az - current_az)
        s.note(current_az=current_az, target_az=target_az, rotation=rotation_angle)
        
        # Grasp the knob
        # The knob has a grip bar; we grasp slightly above the base.
        # We use low-level pick/grab because we don't have a typed 'knob' Part.
        knob_place = place_at(knob_center, z=stove.top)
        # We define a grasp: centered on knob, width suitable for the bar (~3cm)
        plan = plan_grasp(r, center=knob_center, width=0.035, top=stove.top + 0.02, az=None)
        held_knob = grab(r, plan)
        if held_knob is None:
            return s.fail('grasp_miss')
        
        # Determine movement for rotation
        p_start, R_start = held_knob.tcp_for(knob_place, turn=0)
        
        # Rotate TCP position around the knob's vertical axis
        rel_p = np.array(p_start) - np.array(knob_center)
        cos_a = math.cos(rotation_angle)
        sin_a = math.sin(rotation_angle)
        # Rotation in 2D plane (XY)
        new_rel_p = np.array([
            rel_p[0] * cos_a - rel_p[1] * sin_a,
            rel_p[0] * sin_a + rel_p[1] * cos_a,
            rel_p[2]
        ])
        p_end = np.array(knob_center) + new_rel_p
        
        # Rotate orientation (Z axis)
        R_end = rot(np.array([0, 0, 1]), rotation_angle) @ R_start
        
        # Execute rotation in segments to avoid IK issues or collisions
        num_segments = 6
        for i in range(1, num_segments + 1):
            frac = i / num_segments
            # Linear interpolation for position is acceptable for small arcs,
            # but for precision, we calculate the point on the arc.
            angle_frac = rotation_angle * frac
            c_f = math.cos(angle_frac)
            s_f = math.sin(angle_frac)
            p_interp = np.array(knob_center) + np.array([
                rel_p[0] * c_f - rel_p[1] * s_f,
                rel_p[0] * s_f + rel_p[1] * c_f,
                rel_p[2]
            ])
            R_interp = rot(np.array([0, 0, 1]), angle_frac) @ R_start
            r.move_line(p_interp, R_interp, T=0.5)
            
        # Release the knob and return to home
        let_go(r, held_knob)

    return None

