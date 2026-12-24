from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the knob to the red mark.
    The burner, knob, and mark are typically merged into the stove top (tray/block)
    due to their low height. We use color filtering on the point cloud to find them.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Identify the pot (open cylinder)
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
            
        # 2. Identify the stove (the largest part on the table)
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if blocks:
                # Sort by size (approximate area)
                blocks.sort(key=lambda b: b.length * b.width, reverse=True)
                stove = blocks[0]
            else:
                all_parts = sc.all()
                if all_parts:
                    stove = all_parts[0]
                else:
                    return s.fail('perception')

        # 3. Use color filtering to find burner, mark, and knob nose
        # We assume sc.P and sc.rgb are available
        P = sc.P
        C = sc.rgb
        if P is None or C is None:
            return s.fail('perception')
            
        R, G, B = C[:, 0], C[:, 1], C[:, 2]
        
        # Robust masks
        # Red: high R, relatively low G and B
        red_mask = (R > 120) & (R > G * 1.5) & (R > B * 1.5)
        # Black: all channels low
        black_mask = (R < 70) & (G < 70) & (B < 70)
        # White: all channels high
        white_mask = (R > 160) & (G > 160) & (B > 160)
        
        # Extract XY coordinates for points fitting masks
        red_pts = P[red_mask][:, :2]
        black_pts = P[black_mask][:, :2]
        white_pts = P[white_mask][:, :2]
        
        if len(red_pts) < 5 or len(black_pts) < 5 or len(white_pts) < 5:
            s.note(red=len(red_pts), black=len(black_pts), white=len(white_pts))
            return s.fail('perception')
            
        mark_xy = np.mean(red_pts, axis=0)
        burner_xy = np.mean(black_pts, axis=0)
        nose_xy = np.mean(white_pts, axis=0)
        
        # Find the knob axis: the knob is a round base. The nose is on its rim.
        # We search for a dark grey cluster near the white nose.
        grey_mask = (R > 60) & (R < 160) & (abs(R - G) < 30) & (abs(R - B) < 30)
        grey_pts = P[grey_mask]
        
        # Filter grey points near the nose
        dists_to_nose = np.linalg.norm(grey_pts[:, :2] - nose_xy, axis=1)
        knob_cluster = grey_pts[dists_to_nose < 0.05]
        if len(knob_cluster) < 10:
            return s.fail('perception')
        
        knob_xy = np.mean(knob_cluster[:, :2], axis=0)
        knob_top = np.max(knob_cluster[:, 2])
        
    # Create dummy objects for library helpers that expect Part objects
    class DummyPart:
        def __init__(self, kind, center, top, radius=0.03):
            self.kind = kind
            self.center = center
            self.top = top
            self.radius = radius
            self.xyz = np.r_[center, top]
            self.length = radius * 2
            self.width = radius * 2
            self.axis = np.r_[1, 0]

    burner_dummy = DummyPart('disc', burner_xy, stove.top + 0.003)
    knob_dummy = DummyPart('block', knob_xy, knob_top)

    # 4. Place the pot on the burner
    with step(r, 'place_pot') as s:
        dest_pot = place_on(burner_dummy, pot)
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
            
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # 5. Turn the knob to the mark
    with step(r, 'turn_knob') as s:
        # Calculate current pointer angle (from knob axis through nose)
        theta_curr = np.arctan2(nose_xy[1] - knob_xy[1], nose_xy[0] - knob_xy[0])
        # Calculate target angle (from knob axis through mark)
        theta_target = np.arctan2(mark_xy[1] - knob_xy[1], mark_xy[0] - knob_xy[0])
        
        # Shortest turn angle
        delta_theta = (theta_target - theta_curr + np.pi) % (2 * np.pi) - np.pi
        
        # Grasp the knob from above
        dest_knob = place_at(knob_xy, z=knob_top)
        # Using pick_for with a dummy block might fail if it looks again.
        # However, the dummy is enough for planning.
        held_knob, why = pick_for(r, knob_dummy, dest_knob)
        if held_knob is None:
            # Fallback to lower-level pick if pick_for's "look again" fails
            grasp = plan_grasp(r, knob_xy, width=0.03, top=knob_top)
            held_knob = pick(r, grasp)
            if held_knob is None:
                return s.fail('grasp_miss')
            # Manually add a plan to simulate held_knob.plan for rotation
            class Plan: pass
            held_knob.plan = Plan()
            held_knob.plan.az = grasp.az

        # Turn the knob in an arc
        T_curr = r.tcp()
        knob_axis_xyz = np.r_[knob_xy[0], knob_xy[1], T_curr[2]]
        rel_pos = T_curr - knob_axis_xyz
        
        # Interpolate turn in 8 steps for stability
        num_steps = 8
        for i in range(1, num_steps + 1):
            step_theta = delta_theta * (i / num_steps)
            R_mat = rot(np.r_[0, 0, 1], step_theta)
            rotated_rel = R_mat @ rel_pos
            T_step = knob_axis_xyz + rotated_rel
            # The wrist roll follows the turn
            R_step = topdown_R(held_knob.plan.az + step_theta)
            r.move_line(T_step, R_step, T=0.6)
        
        r.open(0.08)
        r.home()

    return None

