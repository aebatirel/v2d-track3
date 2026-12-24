from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the pot on the burner and turn the stove's knob to the red mark.
    
    Strategy:
    1. Perception: Use see(r) to find the stove (tray/block) and pot (cup).
    2. Since burner, knob, and mark are small/low, they might be merged into the stove.
       Filter stove.P for points above stove.top and use objects() to segment them.
    3. Identify burner (round), knob (larger block), and mark (smaller block).
    4. Place pot on burner.
    5. Identify pointer nose on knob using protrusions.
    6. Turn knob in an arc from current nose direction to mark direction.
    """

    with step(r, 'perception') as s:
        sc = see(r)
        
        # 1. Identify the pot
        pot = sc.find('cup')
        if pot is None:
            return s.fail('perception')
        
        # 2. Identify the stove (the largest flat object)
        stove = sc.find('tray')
        if stove is None:
            blocks = sc.all('block')
            if blocks:
                blocks.sort(key=lambda b: b.length * b.width, reverse=True)
                stove = blocks[0]
            else:
                return s.fail('perception')
        
        # 3. Segment smaller objects on the stove using points
        # Filter sc.P_all for points that are above the stove's surface and within its footprint
        P_high = []
        # Ensure stove has geometry for filtering
        if stove.axis is None or stove.normal is None:
            # Fallback to simple bounding box if axis/normal not provided
            bbox_min = np.r_[stove.center[0] - stove.length/2 - 0.01, stove.center[1] - stove.width/2 - 0.01]
            bbox_max = np.r_[stove.center[0] + stove.length/2 + 0.01, stove.center[1] + stove.width/2 + 0.01]
            for p in sc.P_all:
                if p[2] > stove.top + 0.002:
                    if (bbox_min[0] <= p[0] <= bbox_max[0]) and (bbox_min[1] <= p[1] <= bbox_max[1]):
                        P_high.append(p)
        else:
            for p in sc.P_all:
                if p[2] > stove.top + 0.002:
                    dp = p[:2] - stove.center
                    along = np.dot(dp, stove.axis)
                    across = np.dot(dp, stove.normal)
                    if abs(along) < stove.length/2 + 0.01 and abs(across) < stove.width/2 + 0.01:
                        P_high.append(p)
        
        if not P_high:
            # Try finding a disc directly if P_high failed
            burner = sc.find('disc')
            knob = sc.find('block', exclude=[stove])
            mark = sc.find('block', exclude=[stove, knob])
        else:
            # Use the lower-level objects function to split the remaining points
            extra_parts = objects(np.array(P_high))
            
            # Identify burner: most round (fits outline_circle best)
            burner = None
            best_fit = -1
            for p in extra_parts:
                circ = outline_circle(p)
                if circ and circ.fit > best_fit:
                    best_fit = circ.fit
                    burner = p
            
            # Identify knob and mark: the two remaining blocks
            blocks = [p for p in extra_parts if p != burner]
            if len(blocks) >= 2:
                blocks.sort(key=lambda b: b.length * b.width, reverse=True)
                knob = blocks[0]
                mark = blocks[1]
            else:
                # Fallback to the blocks we have
                knob = blocks[0] if blocks else None
                mark = None

        if burner is None or knob is None or mark is None:
            return s.fail('perception')

        # Find the pointer nose on the knob
        prots = protrusions(knob)
        if not prots:
            # Try to find it as a point in the knob's point cloud furthest from center
            # as a last resort, but usually protrusions works
            return s.fail('perception')
        # The nose is typically the most prominent protrusion
        nose = max(prots, key=lambda p: np.linalg.norm(p.center - knob.center))

    # Phase 1: Place Pot on Burner
    with step(r, 'place_pot') as s:
        dest_pot = place_on(burner, pot)
        held_pot, why = pick_for(r, pot, dest_pot)
        if held_pot is None:
            return s.fail(why)
            
        why = put(r, held_pot, dest_pot)
        if why:
            return s.fail(why)

    # Phase 2: Turn Knob to Mark
    with step(r, 'turn_knob') as s:
        # Current pointer direction: vector from knob center to nose center
        curr_dir = np.r_[nose.center[0] - knob.center[0], nose.center[1] - knob.center[1]]
        # Target pointer direction: vector from knob center to mark center
        target_dir = np.r_[mark.center[0] - knob.center[0], mark.center[1] - knob.center[1]]
        
        curr_phi = np.arctan2(curr_dir[1], curr_dir[0])
        target_phi = np.arctan2(target_dir[1], target_dir[0])
        
        # Shortest angular distance
        delta_theta = (target_phi - curr_phi + np.pi) % (2 * np.pi) - np.pi
        
        # Grasp the knob
        dest_knob = place_at(knob.center, z=knob.top)
        held_knob, why = pick_for(r, knob, dest_knob)
        if held_knob is None:
            return s.fail(why)

        # Rotate TCP in an arc
        p_start = r.tcp()
        axis_xy = np.r_[knob.center[0], knob.center[1]]
        rel_vec_xy = p_start[:2] - axis_xy
        
        steps = 10
        initial_az = held_knob.plan.az
        
        for i in range(1, steps + 1):
            theta = delta_theta * (i / steps)
            cos_t, sin_t = np.cos(theta), np.sin(theta)
            rot_mat = np.array([[cos_t, -sin_t], [sin_t, cos_t]])
            new_rel_xy = rot_mat @ rel_vec_xy
            
            target_p = np.r_[axis_xy[0] + new_rel_xy[0], axis_xy[1] + new_rel_xy[1], p_start[2]]
            target_R = topdown_R(initial_az + theta)
            r.move_line(target_p, target_R, T=0.2)
            
        # Release and clean up
        r.open(0.06)
        r.home()

    return None

ACTION: TEST
