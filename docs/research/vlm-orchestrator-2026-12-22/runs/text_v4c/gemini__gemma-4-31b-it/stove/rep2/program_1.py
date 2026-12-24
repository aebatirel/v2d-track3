from lib4 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the knob to the red mark.
    - Pot is a 'cup'.
    - Burner is a 'disc'.
    - Knob is a 'block' or a smaller 'disc'.
    - Mark is identified by red points in the scene.
    - Pointer is identified by white points near the knob.
    """
    with step(r, 'perception') as s:
        sc = see(r)
        # 1. Find the pot
        pot = sc.find('cup')
        # 2. Find the burner (the largest disc on the stove)
        discs = sc.all('disc')
        if not pot or not discs:
            return s.fail('perception')
        burner = max(discs, key=lambda x: x.radius)
        
        # 3. Find the knob (likely a 'block', or the other disc)
        knob = sc.find('block')
        if knob is None:
            if len(discs) > 1:
                knob = min(discs, key=lambda x: x.radius)
            else:
                # Fallback: search for any other round part that isn't the burner
                others = sc.all('block') #already tried sc.find('block')
                if not others:
                    return s.fail('perception')
                knob = others[0]
        
        # 4. Identify the red mark (red points)
        red_pts = []
        for p, color in zip(sc.P, sc.rgb):
            # Simple red detection: R is high, G and B are low
            if color[0] > 150 and color[1] < 120 and color[2] < 120:
                red_pts.append(p)
        if not red_pts:
            return s.fail('perception')
        mark_xy = np.mean([p[:2] for p in red_pts], axis=0)
        
        # 5. Identify the pointer (white point furthest from knob center)
        knob_center = np.array(knob.center)
        white_pts = []
        for p, color in zip(sc.P, sc.rgb):
            # Simple white detection: R, G, and B are all high
            if color[0] > 160 and color[1] > 160 and color[2] > 160:
                if np.linalg.norm(p[:2] - knob_center) < 0.05:
                    white_pts.append(p)
        if not white_pts:
            return s.fail('perception')
        # The pointer is the point that sticks out the most
        pointer_xy = max(white_pts, key=lambda p: np.linalg.norm(p[:2] - knob_center))[:2]
        
        s.note(mark_xy=mark_xy, pointer_xy=pointer_xy, knob_center=knob_center)

    # --- Phase 1: Place the pot on the burner ---
    with step(r, 'place_pot') as s:
        # The burner top is a known height (~3mm).
        dest = place_on(burner, pot, gap=0.001)
        held, why = pick_for(r, pot, dest)
        if held is None:
            return s.fail(why)
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # --- Phase 2: Turn the knob ---
    with step(r, 'turn_knob') as s:
        C = knob_center
        P_ptr = np.array(pointer_xy)
        P_mark = np.array(mark_xy)
        
        theta_curr = np.arctan2(P_ptr[1] - C[1], P_ptr[0] - C[0])
        theta_target = np.arctan2(P_mark[1] - C[1], P_mark[0] - C[0])
        
        # Shortest path rotation
        diff = theta_target - theta_curr
        diff = (diff + np.pi) % (2 * np.pi) - np.pi
        
        if abs(diff) < 0.05: # Already close enough (approx 3 deg)
            s.note(status='already_aligned')
            return None

        # Define grasp point G on the grip bar.
        # The bar is along the axis from C to P_ptr.
        u_ptr = (P_ptr - C) / np.linalg.norm(P_ptr - C)
        # Grasp slightly inside the pointer nose to be on the bar.
        G = C + 0.012 * u_ptr
        z_grasp = knob.top + 0.005 # Just above the base height
        
        # Approach the knob bar
        # Gripper orientation: perpendicular to the bar for a pinch grasp
        r.move_line(np.append(G, z_grasp + 0.02), topdown_R(theta_curr + np.pi/2), T=1.0)
        r.move_line(np.append(G, z_grasp), topdown_R(theta_curr + np.pi/2), T=0.5)
        
        # Grab the grip bar
        r.close(0.005) 
        r.hold(0.2)
        
        # Rotate the knob in a circular arc
        num_steps = 12
        for i in range(1, num_steps + 1):
            angle = theta_curr + (diff * i / num_steps)
            u_rot = np.array([np.cos(angle), np.sin(angle)])
            # TCP follows the rotated grasp point
            p_rot = C + 0.012 * u_rot
            # Keep gripper tangential to the rotation (perpendicular to the radius)
            r.move_line(np.append(p_rot, z_grasp), topdown_R(angle + np.pi/2), T=0.3)
        
        # Release and return
        r.open(0.04)
        r.move_line(np.append(G, z_grasp + 0.05), topdown_R(theta_curr + np.pi/2), T=0.5)
        r.home()

    return None

