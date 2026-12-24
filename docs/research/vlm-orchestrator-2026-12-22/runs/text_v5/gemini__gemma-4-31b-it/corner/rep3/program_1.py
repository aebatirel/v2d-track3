from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Push a big box into the corner of an L-shaped fence and place a small box on top.
    """
    with step(r, 'perception_1') as s:
        sc = see(r)
        blocks = sc.all('block')
        # The big box is the largest block, small box is the smallest.
        if len(blocks) < 2:
            return s.fail('perception')
        
        sorted_blocks = sorted(blocks, key=lambda b: b.box.size[0] if b.box else 0, reverse=True)
        big_box = sorted_blocks[0]
        small_box = sorted_blocks[-1]
        
        # Identify walls: everything that's not a box.
        # They might be 'board' or 'block'.
        walls = sc.all('board') + [b for b in sc.all('block') if b.id not in (big_box.id, small_box.id)]
        if len(walls) < 2:
            return s.fail('perception')
        
        # Sort walls by length to find the two main ones.
        walls = sorted(walls, key=lambda w: w.length if hasattr(w, 'length') else w.box.size[0] if w.box else 0, reverse=True)
        w1, w2 = walls[0], walls[1]
        
        # Back wall is the one whose normal is roughly aligned with the vector to the base.
        # The task says the back wall faces the arm's base.
        def get_wall_info(w):
            if w.kind == 'board':
                center, axis, normal, length = w.center, w.axis, w.normal, w.length
            else:
                # For blocks acting as walls, use the box geometry.
                center, axis, normal, length = w.box.center, w.box.u, w.box.v, w.box.size[0]
            return center, axis, normal, length

        c1, a1, n1, l1 = get_wall_info(w1)
        c2, a2, n2, l2 = get_wall_info(w2)
        
        # Normal of back wall should point roughly towards origin.
        # We check alignment of n1 and -c1.
        if np.dot(n1, -c1) < np.dot(n2, -c2):
            back_wall, side_wall = w2, w1
            cb, ab, nb, lb = c2, a2, n2, l2
            cs, as_, ns, ls = c1, a1, n1, l1
        else:
            back_wall, side_wall = w1, w2
            cb, ab, nb, lb = c1, a1, n1, l1
            cs, as_, ns, ls = c2, a2, n2, l2
            
        # Ensure normals point away from the wall into the scene.
        # Back wall normal should be aligned with -cb.
        n_back = nb if np.dot(nb, -cb) > 0 else -nb
        # Side wall normal should be roughly perpendicular to n_back.
        n_side = ns if np.dot(ns, -cs) > 0 else -ns
        
        # Corner is the end of the back wall closest to the side wall.
        end1 = cb + (lb/2) * ab
        end2 = cb - (lb/2) * ab
        p_corner = end1 if np.linalg.norm(end1 - cs) < np.linalg.norm(end2 - cs) else end2
        
        # Target center of big box. Account for wall thickness (~1cm).
        # The target is flush against both walls.
        wall_thick = 0.01
        p_corner_inner = p_corner + (wall_thick/2) * n_back + (wall_thick/2) * n_side
        w_big = big_box.box.size[0]
        c_target = p_corner_inner + (w_big/2) * n_back + (w_big/2) * n_side

    # Pushing the big box.
    # Close gripper to use it as a pusher.
    r.open(0.0)
    push_height = 0.02
    
    # Push 1: Towards the back wall.
    with step(r, 'push_back') as s:
        p_start = big_box.center + (w_big/2) * n_back + np.r_[0, 0, push_height]
        p_end = c_target + (w_big/2) * n_back + np.r_[0, 0, push_height]
        
        # Approach from above
        r.move_line(p_start + np.r_[0, 0, 0.05], topdown_R(0), 1.0)
        r.move_line(p_start, topdown_R(0), 1.0)
        r.move_line(p_end, topdown_R(0), 2.0)
    
    # Update positions after first push.
    sc = see(r)
    big_box_id = big_box.id
    big_box = sc.get(big_box)
    if big_box is None:
        # Find largest block if identity is lost.
        blocks = sc.all('block')
        big_box = sorted(blocks, key=lambda b: b.box.size[0] if b.box else 0, reverse=True)[0]

    # Push 2: Towards the side wall.
    with step(r, 'push_side') as s:
        p_start = big_box.center + (w_big/2) * n_side + np.r_[0, 0, push_height]
        p_end = c_target + (w_big/2) * n_side + np.r_[0, 0, push_height]
        
        r.move_line(p_start + np.r_[0, 0, 0.05], topdown_R(0), 1.0)
        r.move_line(p_start, topdown_R(0), 1.0)
        r.move_line(p_end, topdown_R(0), 2.0)

    # Final perception for stacking.
    with step(r, 'perception_2') as s:
        sc = see(r)
        # Use IDs from initial sc to keep consistency.
        big_box = sc.get(big_box)
        if big_box is None:
            blocks = sc.all('block')
            big_box = sorted(blocks, key=lambda b: b.box.size[0] if b.box else 0, reverse=True)[0]
        
        small_box = sc.find('block', exclude=(big_box,))
        if small_box is None:
            return s.fail('perception')

    # Place small box on top of big box.
    with step(r, 'stacking') as s:
        # place_on uses the center of the base part's top face.
        dest = place_on(big_box, small_box)
        held, why = pick_for(r, small_box, dest)
        if held is None:
            return s.fail(why)
        
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    return None

