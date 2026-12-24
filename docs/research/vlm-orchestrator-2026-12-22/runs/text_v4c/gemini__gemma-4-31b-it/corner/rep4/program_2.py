from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box into the corner of an L-shaped fence, 
    and put a small box on top of it.
    """
    
    def identify_parts(sc):
        # Collect all potentially rectangular parts
        all_blocks = sc.all('block') + sc.all('board')
        if not all_blocks:
            return None, None, None
        
        # Big box is the largest, small box the smallest
        sorted_blocks = sorted(all_blocks, key=lambda p: p.radius, reverse=True)
        if len(sorted_blocks) < 3:
            return None, None, None
        
        bb = sorted_blocks[0]
        sb = sorted_blocks[-1]
        fence_parts = sorted_blocks[1:-1]
        
        if len(fence_parts) < 2:
            return bb, sb, None
        
        # Distinguish back wall and side wall
        # Back wall is roughly perpendicular to the radial vector from base
        walls = []
        for w in fence_parts:
            axis = w.axis if w.axis is not None else np.array([1.0, 0.0])
            rad = radial(w.center)
            dot_prod = abs(np.dot(axis, rad))
            walls.append((w, dot_prod))
        
        # Back wall: axis perpendicular to radial (dot_prod near 0)
        # Side wall: axis parallel to radial (dot_prod near 1)
        walls.sort(key=lambda x: x[1])
        bw = walls[0][0]
        sw = walls[-1][0]
        
        return bb, sb, (bw, sw)

    def get_perp(axis):
        return np.array([-axis[1], axis[0]])

    with step(r, 'perception') as s:
        sc = see(r)
        bb, sb, fence = identify_parts(sc)
        if bb is None or sb is None or fence is None:
            return s.fail('perception')
        bw, sw = fence
        
        # Determine the corner point (intersection of walls)
        bw_ends = [bw.center + (bw.length/2)*bw.axis, bw.center - (bw.length/2)*bw.axis]
        sw_ends = [sw.center + (sw.length/2)*sw.axis, sw.center - (sw.length/2)*sw.axis]
        
        p_corner = None
        min_dist = float('inf')
        for b_end in bw_ends:
            for s_end in sw_ends:
                d = np.linalg.norm(b_end - s_end)
                if d < min_dist:
                    min_dist = d
                    p_corner = b_end
                    
        # Normals pointing into the corner (towards where the box should be)
        n_bw_cand = get_perp(bw.axis)
        n_back = n_bw_cand if np.dot(bb.center - bw.center, n_bw_cand) > 0 else -n_bw_cand
        
        n_sw_cand = get_perp(sw.axis)
        n_side = n_sw_cand if np.dot(bb.center - sw.center, n_sw_cand) > 0 else -n_sw_cand
        
        w_bb = bb.width
        # Target center of the big box when flush in the corner
        c_target = p_corner + (w_bb/2)*n_back + (w_bb/2)*n_side

    # Pushing Phase
    # Use the gripper as a flat pusher
    r.open(0.0) 

    with step(r, 'push_to_back') as s:
        # Push 1: Align with the back wall
        push_dir = -n_back
        # TCP start: slightly behind the current center relative to push direction
        start_p = np.array([bb.center[0] - (w_bb/2 + 0.02)*push_dir[0], 
                            bb.center[1] - (w_bb/2 + 0.02)*push_dir[1], 
                            bb.top - 0.01])
        # TCP end: slightly behind the target center
        end_p = np.array([c_target[0] - (w_bb/2 + 0.02)*push_dir[0], 
                          c_target[1] - (w_bb/2 + 0.02)*push_dir[1], 
                          bb.top - 0.01])
        
        rot = topdown_R(np.arctan2(push_dir[1], push_dir[0]))
        r.move_line(start_p, rot, 1.0)
        r.move_line(end_p, rot, 3.0)
        r.home()

    with step(r, 'push_to_side') as s:
        # Update big box position to find a better push start
        sc2 = see(r)
        bb2 = sc2.find('block', near=c_target) or sc2.find('board', near=c_target)
        if bb2 is None: return s.fail('perception')
        
        # Push 2: Slide along the back wall into the side wall
        push_dir = -n_side
        start_p = np.array([bb2.center[0] - (w_bb/2 + 0.02)*push_dir[0], 
                            bb2.center[1] - (w_bb/2 + 0.02)*push_dir[1], 
                            bb2.top - 0.01])
        end_p = np.array([c_target[0] - (w_bb/2 + 0.02)*push_dir[0], 
                          c_target[1] - (w_bb/2 + 0.02)*push_dir[1], 
                          bb2.top - 0.01])
        
        rot = topdown_R(np.arctan2(push_dir[1], push_dir[0]))
        r.move_line(start_p, rot, 1.0)
        r.move_line(end_p, rot, 3.0)
        r.home()

    # Stacking Phase
    with step(r, 'stack_small_box') as s:
        sc3 = see(r)
        # Identify the small box and the now-cornered big box
        all_blocks = sc3.all('block')
        if not all_blocks:
            return s.fail('perception')
        sb3 = sorted(all_blocks, key=lambda p: p.radius)[0]
        bb3 = sc3.find('block', near=c_target) or sc3.find('board', near=c_target)
        if bb3 is None:
            return s.fail('perception')
            
        dest = place_on(bb3, sb3)
        held, why = pick_for(r, sb3, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    return None

ACTION: TEST
