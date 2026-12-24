from lib4 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove knob to the red mark.
    """
    # 1. Perception Phase
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Pot is a cup, stove is a tray
        pot = sc.find('cup')
        stove = sc.find('tray')
        if pot is None or stove is None:
            return s.fail('perception')
        
        # The burner is a black disc. It should be recognized as a 'disc' by the library.
        burner = sc.find('disc')
        if burner is None:
            # Fallback: The burner is the large black area on the stove
            P = np.array(sc.P)
            rgb = np.array(sc.rgb)
            if len(rgb) == 0:
                return s.fail('perception')
            
            stove_center = np.array(stove.center)
            mask_stove = np.linalg.norm(P[:, :2] - stove_center, axis=1) < 0.15
            mask_black = (rgb[:, 0] < 80) & (rgb[:, 1] < 80) & (rgb[:, 2] < 80) & mask_stove
            if not np.any(mask_black):
                return s.fail('perception')
            
            # We distinguish burner from knob using position: burner is further from the arm (usually)
            # or simply larger. We'll look for the larger black cluster.
            black_pts = P[mask_black][:, :2]
            # Since burner is a disc, we can just use the mean of the black points as a rough burner center
            # and refine later, but if we have multiple clusters, we need to split.
            # For now, let's try a simple approach.
            burner_center = np.mean(black_pts, axis=0)
            # Create a dummy object for place_on
            class DummyPart:
                def __init__(self, center, top):
                    self.center = center
                    self.top = top
                    self.kind = 'disc'
                    self.radius = 0.032
            burner = DummyPart(burner_center, stove.top)
        
        # Mark: Red dot
        P = np.array(sc.P)
        rgb = np.array(sc.rgb)
        mask_stove = np.linalg.norm(P[:, :2] - np.array(stove.center), axis=1) < 0.15
        mask_red = (rgb[:, 0] > 140) & (rgb[:, 1] < 110) & (rgb[:, 2] < 110) & mask_stove
        if not np.any(mask_red):
            return s.fail('perception')
        mark_center = np.mean(P[mask_red][:, :2], axis=0)
        
        # Knob: Dark grey base with white pointer
        mask_white = (rgb[:, 0] > 180) & (rgb[:, 1] > 180) & (rgb[:, 2] > 180) & mask_stove
        if not np.any(mask_white):
            return s.fail('perception')
        pointer_center = np.mean(P[mask_white][:, :2], axis=0)
        
        # The knob axis is the center of the dark grey base. 
        # It's the black cluster nearest to the white pointer.
        mask_black = (rgb[:, 0] < 120) & (rgb[:, 1] < 120) & (rgb[:, 2] < 120) & mask_stove
        black_pts = P[mask_black][:, :2]
        dists_to_pointer = np.linalg.norm(black_pts - pointer_center, axis=1)
        knob_pts = black_pts[dists_to_pointer < 0.04]
        if len(knob_pts) == 0:
            return s.fail('perception')
        knob_center = np.mean(knob_pts, axis=0)
        
        s.note(burner=burner.center, mark=mark_center, knob=knob_center, pointer=pointer_center)

    # 2. Place pot on burner
    with step(r, 'place_pot') as s:
        # Use a small gap to ensure it sits on the burner top (3mm)
        dest = place_on(burner, pot, gap=0.001)
        held_pot, why = pick_for(r, pot, dest)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest)
        if why:
            return s.fail(why)

    # 3. Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        # Rotation calculation
        curr_az = math.atan2(pointer_center[1] - knob_center[1], pointer_center[0] - knob_center[0])
        target_az = math.atan2(mark_center[1] - knob_center[1], mark_center[0] - knob_center[0])
        delta_theta = wrap(target_az - curr_az)
        s.note(delta_theta=delta_theta)
        
        # Grasp the knob. The knob has a grip bar ~12-15mm tall.
        # We target a grasp just above the stove top.
        knob_grasp_z = stove.top + 0.012
        #- the base is ~3cm across.
        plan = plan_grasp(r, center=knob_center, width=0.035, top=knob_grasp_z, az=None)
        held_knob = grab(r, plan)
        if held_knob is None:
            return s.fail('grasp_miss')
        
        # Move the knob in an arc
        # Start TCP position
        p0 = r.tcp()
        v = np.array(p0[:2]) - knob_center
        R0 = r.q # Use current rotation as base
        
        # We use move_line in small segments to simulate the rotation
        num_steps = 10
        for i in range(1, num_steps + 1):
            angle = delta_theta * (i / num_steps)
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            
            # Rotate the offset vector v
            v_rot = np.array([
                v[0] * cos_a - v[1] * sin_a,
                v[0] * sin_a + v[1] * cos_a
            ])
            
            # New TCP position
            p_new = np.array([knob_center[0] + v_rot[0], knob_center[1] + v_rot[1], p0[2]])
            
            # Rotate the orientation around the Z axis
            R_new = rot(np.array([0, 0, 1]), angle) @ topdown_R(0) # Rough orientation
            # Since the arm is 5-axis, we just need the TCP to follow the arc.
            # To be safer, we can keep the orientation constant relative to the knob axis.
            # Let's use move_line with the original rotation if possible, or update it.
            
            # More robust: just move the TCP. The arm will handle IK.
            # We use a fixed orientation that is roughly perpendicular to the knob.
            r.move_line(p_new, topdown_R(math.atan2(v_rot[1], v_rot[0]) + math.pi/2), T=0.5)
            
        let_go(r, held_knob)

    return None

ACTION: TEST
