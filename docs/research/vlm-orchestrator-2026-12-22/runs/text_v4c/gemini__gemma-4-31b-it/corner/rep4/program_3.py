from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box into the corner of an L-shaped fence, 
    and put a small box on top of it.
    """
    
    def identify_parts(sc):
        # Collect all potentially rectangular parts
        all_candidates = sc.all('block') + sc.all('board')
        if len(all_candidates) < 4: # 1 big box, 1 small box, 2 walls
            return None, None, None
        
        # Big box is the largest, small box the smallest
        sorted_parts = sorted(all_candidates, key=lambda p: p.radius, reverse=True)
        bb = sorted_parts[0]
        sb = sorted_parts[-1]
        fence_parts = sorted_parts[1:-1]
        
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
        walls.sort(key=lambda x: x[1])
        bw = walls[0][0]
        sw = walls[-1][0]
        
        return bb, sb, (bw, sw)

    with step(r, 'perception') as s:
        sc = see(r)
        bb, sb, fence = identify_parts(sc)
        if bb is None or sb is None or fence is None:
            return s.fail('perception')
        bw, sw = fence
        
        # Determine normals pointing into the corner (from wall to box)
        # bw.normal is given as a unit vector across the long side
        n_back = bw.normal if np.dot(bb.center - bw.center, bw.normal) > 0 else -bw.normal
        n_side = sw.normal if np.dot(bb.center - sw.center, sw.normal) > 0 else -sw.normal
        
        # Intersection of inner edges (thickness = 1cm)
        p1 = bw.center + n_back * 0.005
        v1 = bw.axis
        p2 = sw.center + n_side * 0.005
        v2 = sw.axis
        
        # Solve p1 + t*v1 = p2 + s*v2  =>  t*v1 - s*v2 = p2 - p1
        rhs = p2 - p1
        mat = np.array([v1, -v2]).T
        try:
            sol = np.linalg.solve(mat, rhs)
            t = sol[0]
            p_corner = p1 + t * v1
        except np.linalg.LinAlgError:
            return s.fail('perception')
            
        w_bb = bb.width
        # Target center: flush against both walls
        c_target = p_corner + (w_bb/2)*n_back + (w_bb/2)*n_side

    # Use the closed gripper as a flat pusher
    r.open(0.0) 

    with step(r, 'push_to_back') as s:
        # Push 1: Align with the back wall (Direction: -n_back)
        # TCP stays on the side of the box opposite to the back wall
        push_dir = -n_back
        # Start TCP: a bit in front of current center
        tcp_start = bb.center - push_dir * (w_bb/2 + 0.02)
        # End TCP: a bit in front of target center, slightly over-pushed for flushness
        tcp_end = c_target - push_dir * (w_bb/2 + 0.005)
        
        rot = topdown_R(np.arctan2(push_dir[1], push_dir[0]))
        r.move_line(tcp_start, rot, 1.0)
        r.move_line(tcp_end, rot, 3.0)
        r.home()

    with step(r, 'push_to_side') as s:
        # Re-perceive to get current big box position
        sc2 = see(r)
        # Big box is the largest block/board
        all_blocks = sc2.all('block') + sc2.all('board')
        if not all_blocks: return s.fail('perception')
        bb2 = sorted(all_blocks, key=lambda p: p.radius, reverse=True)[0]
        
        # Push 2: Slide along the back wall into the side wall (Direction: -n_side)
        push_dir = -n_side
        tcp_start = bb2.center - push_dir * (w_bb/2 + 0.02)
        tcp_end = c_target - push_dir * (w_bb/2 + 0.005)
        
        rot = topdown_R(np.arctan2(push_dir[1], push_dir[0]))
        r.move_line(tcp_start, rot, 1.0)
        r.move_line(tcp_end, rot, 3.0)
        r.home()

    # Stacking Phase
    with step(r, 'stack_small_box') as s:
        sc3 = see(r)
        all_blocks = sc3.all('block') + sc3.all('board')
        if len(all_blocks) < 2:
            return s.fail('perception')
        
        # bb3 is the largest, sb3 is the smallest
        sorted_blocks = sorted(all_blocks, key=lambda p: p.radius, reverse=True)
        bb3 = sorted_blocks[0]
        sb3 = sorted_blocks[-1]
            
        dest = place_on(bb3, sb3)
        held, why = pick_for(r, sb3, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    return None
