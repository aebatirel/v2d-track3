from lib4 import *
import numpy as np

def run(r, sk):
    """
    Task: Push a big box into the corner of an L-shaped fence, 
    and put a small box on top of it.
    """
    
    # Helper to find the big box, small box and fence walls
    def identify_parts(sc):
        # Big box is the largest block (10.5-12 cm)
        # Small box is the smallest block (3.0-3.6 cm)
        # Fence consists of two thin long blocks or boards
        blocks = sc.all('block') + sc.all('board')
        if not blocks:
            return None, None, None
        
        # Sort blocks by area/size (radius or width)
        sorted_blocks = sorted(blocks, key=lambda p: p.radius, reverse=True)
        
        bb = sorted_blocks[0]  # Likely the big box
        sb = sorted_blocks[-1] # Likely the small box
        fence = sorted_blocks[1:-1]
        
        if len(fence) < 2:
            return bb, sb, None
        
        # Identify back wall (perpendicular to arm's radial) and side wall (parallel)
        # Back wall: axis is nearly perpendicular to radial(center)
        # Side wall: axis is nearly parallel to radial(center)
        walls = []
        for w in fence:
            # Use axis for boards and blocks
            axis = w.axis if w.axis is not None else np.array([1.0, 0.0])
            rad = radial(w.center)
            dot_prod = abs(np.dot(axis, rad))
            walls.append((w, dot_prod))
            
        # The one with dot_prod near 0 is the back wall; near 1 is the side wall
        # Let's sort by dot_prod
        walls.sort(key=lambda x: x[1])
        bw = walls[0][0] # Back wall (axis perpendicular to radial)
        sw = walls[-1][0] # Side wall (axis parallel to radial)
        
        return bb, sb, (bw, sw)

    def get_perp(axis):
        return np.array([-axis[1], axis[0]])

    with step(r, 'perception') as s:
        sc = see(r)
        bb, sb, fence = identify_parts(sc)
        if bb is None or sb is None or fence is None:
            return s.fail('perception')
        bw, sw = fence
        
        # Corner is where the two walls meet
        # Find the ends of each wall
        bw_ends = [bw.center + (bw.length/2)*bw.axis, bw.center - (bw.length/2)*bw.axis]
        sw_ends = [sw.center + (sw.length/2)*sw.axis, sw.center - (sw.length/2)*sw.axis]
        
        p_corner = None
        min_dist = float('inf')
        for b_end in bw_ends:
            for s_end in sw_ends:
                dist = np.linalg.norm(b_end - s_end)
                if dist < min_dist:
                    min_dist = dist
                    p_corner = b_end
                    
        # Calculate normals pointing into the corner area (towards the big box)
        # Back wall normal
        n_bw_cand = get_perp(bw.axis)
        n_back = n_bw_cand if np.dot(bb.center - bw.center, n_bw_cand) > 0 else -n_bw_cand
        
        # Side wall normal
        n_sw_cand = get_perp(sw.axis)
        n_side = n_sw_cand if np.dot(bb.center - sw.center, n_sw_cand) > 0 else -n_sw_cand
        
        w_bb = bb.width
        c_target = p_corner + (w_bb/2)*n_back + (w_bb/2)*n_side

    # Pushing phase
    with step(r, 'push_big_box') as s:
        r.close()
        
        # First push: towards the back wall to align
        n_push_1 = -n_back
        p_start_1 = np.array([bb.center[0] + (w_bb/2 + 0.02)*n_push_1[0], 
                             bb.center[1] + (w_bb/2 + 0.02)*n_push_1[1], 
                             bb.top - 0.01])
        p_end_1 = np.array([c_target[0] + (w_bb/2 + 0.02)*n_push_1[0], 
                            c_target[1] + (w_bb/2 + 0.02)*n_push_1[1], 
                            bb.top - 0.01])
        
        r.move_line(p_start_1, topdown_R(np.arctan2(n_push_1[1], n_push_1[0])), 2.0)
        r.move_line(p_end_1, topdown_R(np.arctan2(n_push_1[1], n_push_1[0])), 3.0)
        
        r.home()
        
        # Look again to find the updated big box position
        sc2 = see(r)
        bb2 = sc2.find('block', near=c_target)
        if bb2 is None:
            # Try board if it was detected as one
            bb2 = sc2.find('board', near=c_target)
            if bb2 is None: return s.fail('perception')
            
        # Second push: towards the side wall to corner it
        n_push_2 = -n_side
        p_start_2 = np.array([bb2.center[0] + (w_bb/2 + 0.02)*n_push_2[0], 
                             bb2.center[1] + (w_bb/2 + 0.02)*n_push_2[1], 
                             bb2.top - 0.01])
        p_end_2 = np.array([c_target[0] + (w_bb/2 + 0.02)*n_push_2[0], 
                            c_target[1] + (w_bb/2 + 0.02)*n_push_2[1], 
                            bb2.top - 0.01])
        
        r.move_line(p_start_2, topdown_R(np.arctan2(n_push_2[1], n_push_2[0])), 2.0)
        r.move_line(p_end_2, topdown_R(np.arctan2(n_push_2[1], n_push_2[0])), 3.0)
        
        r.home()

    # Stacking phase
    with step(r, 'stack_small_box') as s:
        sc3 = see(r)
        # Small box is the smaller block remaining
        sb3 = sc3.find('block', within=0.5) # Find any small block
        # Let's be more specific: search for the one with the smallest radius
        all_blocks = sc3.all('block')
        if not all_blocks:
            return s.fail('perception')
        sb3 = sorted(all_blocks, key=lambda p: p.radius)[0]
        
        bb3 = sc3.find('block', near=c_target)
        if bb3 is None:
            bb3 = sc3.find('board', near=c_target)
            if bb3 is None: return s.fail('perception')
            
        dest = place_on(bb3, sb3)
        held, why = pick_for(r, sb3, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    return None

ACTION: TEST
