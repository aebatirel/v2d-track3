from lib4 import *
import numpy as np

def run(r, sk, **options):
    # The big box is too wide for the gripper; it must be pushed into the corner.
    # The fence consists of a back wall and a side wall.
    
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        boards = sc.all('board')
        
        if len(blocks) < 2:
            return s.fail('perception')
        
        # The big box is the larger block
        sorted_blocks = sorted(blocks, key=lambda b: b.radius, reverse=True)
        big_box = sorted_blocks[0]
        small_box = sorted_blocks[1]
        
        # Fence detection: look for two boards or long blocks
        all_long = boards + [b for b in blocks if b != big_box and b != small_box]
        if len(all_long) < 2:
            return s.fail('perception')
            
        # Sort long parts by length
        all_long = sorted(all_long, key=lambda b: b.length, reverse=True)
        wall1, wall2 = all_long[0], all_long[1]
        
        # Back wall: runs roughly square to the arm's reach (normal is roughly radial)
        # Side wall: perpendicular to the back wall.
        c1 = np.array(wall1.center)
        c2 = np.array(wall2.center)
        r1 = c1 / np.linalg.norm(c1)
        r2 = c2 / np.linalg.norm(c2)
        
        # The back wall is the one whose normal is most aligned with the radial vector.
        # A board's normal is given in .normal.
        n1 = np.array(wall1.normal)
        n2 = np.array(wall2.normal)
        
        # Compare normal alignment with radial vectors
        if abs(np.dot(n1, r1)) > abs(np.dot(n2, r2)):
            back_wall, side_wall = wall1, wall2
        else:
            back_wall, side_wall = wall2, wall1
            
    # Define workspace normals for pushing.
    # NB points from the back wall into the workspace.
    # NS points from the side wall into the workspace.
    ab = np.array(back_wall.axis)
    as_ = np.array(side_wall.axis)
    cb = np.array(back_wall.center)
    cs = np.array(side_wall.center)
    
    # NB is roughly -cb / |cb|
    nb = -cb / np.linalg.norm(cb)
    # NS is perpendicular to as_ and points away from the wall
    # We can determine NS by the fact that the corner is at the end of the walls.
    # Let's use the relative position of the big box to find the correct normal.
    # The big box is "in front" of the fence.
    test_ns = np.array([-as_[1], as_[0]])
    if np.dot(test_ns, np.array(big_box.center) - cs) < 0:
        test_ns = -test_ns
    ns = test_ns

    # Pushing Strategy: 
    # 1. Push big box against back wall to align and set depth.
    # 2. Push big box against side wall to align and set lateral position.
    
    with step(r, 'push_back') as s:
        curr_center = np.array(big_box.center)
        push_start = curr_center + 0.07 * nb
        push_end = curr_center - 0.12 * nb
        
        # move_line requires (x, y, z) and a rotation matrix.
        r_rot = topdown_R(0)
        r.move_line([*push_start, 0.02], r_rot, 1.0)
        r.move_line([*push_end, 0.02], r_rot, 2.0)
        r.home()
        
    with step(r, 'perception_after_push') as s:
        # Re-see to get updated big box position for the second push.
        sc = see(r)
        big_box = sc.find('block', near=big_box.center, within=0.15)
        if big_box is None:
            return s.fail('perception')
        curr_center = np.array(big_box.center)

    with step(r, 'push_side') as s:
        push_start = curr_center + 0.07 * ns
        push_end = curr_center - 0.12 * ns
        r_rot = topdown_R(0)
        r.move_line([*push_start, 0.02], r_rot, 1.0)
        r.move_line([*push_end, 0.02], r_rot, 2.0)
        r.home()

    # Now place the small box on top of the big box.
    # We need to re-see everything for a fresh place_on.
    with step(r, 'final_look') as s:
        sc = see(r)
        big_box = sc.find('block', near=big_box.center, within=0.15)
        small_box = sc.find('block', exclude=(big_box,))
        if big_box is None or small_box is None:
            return s.fail('perception')
            
    with step(r, 'place_small') as s:
        # The small box is a cube; we place it on the center of the big box's top.
        # place_on is appropriate here.
        dest = place_on(big_box, small_box)
        
        held, why = pick_for(r, small_box, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    return None

