from lib5 import *
import numpy as np

class DummyPart:
    """A simple object to mimic a Part for use with lib5 helpers."""
    def __init__(self, kind, center, top, radius=0.02, **kwargs):
        self.kind = kind
        self.center = np.array(center)
        self.top = top
        self.radius = radius
        for k, v in kwargs.items():
            setattr(self, k, v)
    
    def __eq__(self, other):
        return getattr(self, 'id', None) == getattr(other, 'id', None)

def find_colored_points(rgb, P, color_fn, z_range):
    """Finds points that match a specific color and z-range."""
    mask = []
    for i in range(len(P)):
        z = P[i, 2]
        if z_range[0] <= z <= z_range[1]:
            c = rgb[i]
            if color_fn(c):
                mask.append(True)
            else:
                mask.append(False)
        else:
            mask.append(False)
    return P[mask]

def run(r, sk, **options):
    """
    Task: Put the pot on the burner of a toy stove, and turn the stove's knob 
    until its pointer points at the red mark beside it.
    """
    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Stove is likely a tray or block
        stove = sc.find('tray')
        if stove is None:
            stove = sc.find('block')
        
        pot = sc.find('cup')
        if stove is None or pot is None:
            return s.fail('perception: stove or pot not found')
            
        # To find the burner, knob, and mark, we use the raw RGB points 
        # because they might be merged into the stove part.
        rgb, P_raw = r.look()
        P = drop_robot(r, P_raw)
        
        # Height of stove top is stove.top. 
        # Burner: ~3mm above stove, black.
        # Mark: ~4mm above stove, red.
        # Knob: ~6-20mm above stove, dark grey.
        
        # Burner points: Black (low sum of RGB)
        burner_pts = find_colored_points(rgb, P, 
            lambda c: sum(c) < 200, 
            (stove.top, stove.top + 0.01))
        
        # Mark points: Red (high R, low G and B)
        mark_pts = find_colored_points(rgb, P, 
            lambda c: c[0] > 120 and c[0] > c[1] + 40 and c[0] > c[2] + 40, 
            (stove.top, stove.top + 0.01))
            
        # Knob points: Dark grey / tallest on stove
        knob_pts = find_colored_points(rgb, P, 
            lambda c: 100 < sum(c) < 400, 
            (stove.top + 0.005, stove.top + 0.05))
        
        if len(burner_pts) < 10 or len(mark_pts) < 10 or len(knob_pts) < 10:
            # If color detection fails, fallback to any points on the stove 
            # but separated by height (not ideal, but better than failing)
            return s.fail('perception: failed to find burner, mark, or knob by color')
        
        burner_xy = np.mean(burner_pts[:, :2], axis=0)
        mark_xy = np.mean(mark_pts[:, :2], axis=0)
        knob_xy = np.mean(knob_pts[:, :2], axis=0)
        
        # Create dummy Part objects so we can use lib5 helpers
        burner = DummyPart('disc', burner_xy, stove.top + 0.003, radius=0.032)
        mark = DummyPart('block', mark_xy, stove.top + 0.004, radius=0.003)
        knob = DummyPart('block', knob_xy, stove.top + 0.02, radius=0.016)

    # 2. Place the pot on the burner
    with step(r, 'place_pot') as s:
        # place_on works with our DummyPart burner
        dest_pot = place_on(burner, pot)
        
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
        
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 3. Turn the knob
    with step(r, 'turn_knob') as s:
        # Estimate pointer position. The pointer is the white nose.
        # Look for white points on the knob.
        rgb_knob, P_knob = r.look()
        P_knob = drop_robot(r, P_knob)
        # White points: High R, G, and B
        white_pts = find_colored_points(rgb_knob, P_knob, 
            lambda c: sum(c) > 500, 
            (stove.top, stove.top + 0.05))
        
        if len(white_pts) > 10:
            # Find the white point furthest from the knob center
            dists = np.linalg.norm(white_pts[:, :2] - knob_xy, axis=1)
            nose_xy = white_pts[np.argmax(dists), :2]
            curr_angle = np.arctan2(nose_xy[1] - knob_xy[1], nose_xy[0] - knob_xy[0])
        else:
            # Fallback to knob's general azimuth if pointer not found
            curr_angle = 0.0 # Assuming OFF (towards arm) if not seen

        target_angle = np.arctan2(mark_xy[1] - knob_xy[1], mark_xy[0] - knob_xy[0])
        diff = (target_angle - curr_angle + np.pi) % (2 * np.pi) - np.pi
        
        # Grasp the knob.
        knob_place = place_at(knob_xy, z=knob.top)
        held_knob, why = pick_for(r, knob, knob_place)
        if held_knob is None:
            return s.fail(why)
            
        # Rotate the knob using an arc of move_line calls
        p_start = r.tcp()
        v_start = p_start[:2] - knob_xy
        dist_r = np.linalg.norm(v_start)
        theta_start = np.arctan2(v_start[1], v_start[0])
        
        n_steps = 12
        for i in range(1, n_steps + 1):
            u = i / n_steps
            angle_now = theta_start + u * diff
            p_now_xy = knob_xy + dist_r * np.array([np.cos(angle_now), np.sin(angle_now)])
            r.move_line(np.r_[p_now_xy, p_start[2]], p_start[3:], T=0.2)
        
        let_go(r, held_knob)

    return None

