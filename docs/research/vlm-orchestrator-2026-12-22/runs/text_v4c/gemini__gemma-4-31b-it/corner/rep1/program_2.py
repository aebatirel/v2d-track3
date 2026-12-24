from lib4 import *
import numpy as np

def run(r, sk, **options):
    # The big box is too wide for the gripper; it must be pushed into the corner.
    # Based on previous trials, the big box and fence walls are likely detected as 'tray'.
    
    with step(r, 'perception') as s:
        sc = see(r)
        trays = sc.all('tray')
        blocks = sc.all('block')
        
        if len(trays) < 2:
            # If we don't see enough trays, look for blocks that might be the big box
            # though based on the 'tray' definition (length > 9cm), a 11cm box should be a tray.
            return s.fail('perception')
        
        # Distinguish big box from fence walls.
        # Big box is square: length approx width.
        # Walls are thin: length >> width.
        sorted_trays = sorted(trays, key=lambda t: abs(t.length - t.width))
        big_box = sorted_trays[0]
        
        # The other tray(s) are the fence. If multiple, the largest is usually the fence.
        fence_candidates = [t for t in trays if t != big_box]
        fence = sorted(fence_candidates, key=lambda t: t.length, reverse=True)[0]
        
        small_box = sc.find('block')
        if small_box is None:
            return s.fail('perception')

    # Determine corner geometry
    # Fence 'f' has center Cf, axis Along (longer side), inside_size [s1, s2]
    Cf = np.array(fence.center)
    Along = np.array(fence.axis)
    Ashort = np.array([-Along[1], Along[0]])
    s_long = max(fence.inside_size)
    s_short = min(fence.inside_size)
    
    # Back wall is roughly square to the arm's reach (axis approx perp to radial)
    R = Cf / np.linalg.norm(Cf)
    if abs(np.dot(Along, R)) < abs(np.dot(Ashort, R)):
        Aback = Along
        Aside = Ashort
        s_back, s_side = s_long, s_short
    else:
        Aback = Ashort
        Aside = Along
        s_back, s_side = s_short, s_long
        
    # Normals pointing into the workspace (towards the big box)
    def get_normal(axis, target_pt):
        n = np.array([-axis[1], axis[0]])
        if np.dot(n, target_pt - Cf) < 0:
            n = -n
        return n
    
    Cbox = np.array(big_box.center)
    n_back = get_normal(Aback, Cbox)
    n_side = get_normal(Aside, Cbox)
    
    # Corner is the vertex of the inside_size rectangle opposite the open side.
    # Inside size is the bounding box of the interior of the L.
    Ccorner = Cf - (s_back/2) * n_back - (s_side/2) * n_side
    
    # Target center for big box
    W = big_box.radius * 2  # Approximation for square box
    Ctarget = Ccorner + (W/2) * n_back + (W/2) * n_side
    
    # Pushing Strategy: 
    # 1. Push against the back wall (to align and set distance from back wall).
    # 2. Push against the side wall (to align and set distance from side wall).
    
    with step(r, 'push_back') as s:
        # To push the box towards the back wall, gripper is on the side opposite the wall.
        push_start = Cbox + (W/2) * n_back
        push_end = Ctarget + (W/2) * n_back - 0.05 * n_back # Push firmly
        
        r_rot = topdown_R(0)
        # We use a low z to ensure we push the box's center
        r.move_line([*push_start, 0.02], r_rot, 1.0)
        r.move_line([*push_end, 0.02], r_rot, 2.0)
        r.home()
        
    with step(r, 'perception_mid') as s:
        sc = see(r)
        big_box = sc.find('tray', near=Ctarget, within=0.2)
        if big_box is None:
            return s.fail('perception')
        Cbox_mid = np.array(big_box.center)

    with step(r, 'push_side') as s:
        push_start = Cbox_mid + (W/2) * n_side
        push_end = Ctarget + (W/2) * n_side - 0.05 * n_side
        
        r_rot = topdown_R(0)
        r.move_line([*push_start, 0.02], r_rot, 1.0)
        r.move_line([*push_end, 0.02], r_rot, 2.0)
        r.home()

    # Final phase: put the small box on top of the big box.
    with step(r, 'final_look') as s:
        sc = see(r)
        big_box = sc.find('tray', near=Ctarget, within=0.2)
        small_box = sc.find('block')
        if big_box is None or small_box is None:
            return s.fail('perception')
            
    with step(r, 'place_small') as s:
        # Place the small box on the top face of the big box.
        dest = place_on(big_box, small_box)
        
        held, why = pick_for(r, small_box, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)
            
    return None
