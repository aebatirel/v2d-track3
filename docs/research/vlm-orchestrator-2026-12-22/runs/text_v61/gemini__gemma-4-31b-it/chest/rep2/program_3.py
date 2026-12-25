from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    Steps:
    1. Open the hinged lid of the chest using its knob.
    2. Put the cube into the chest.
    3. Close the lid.
    """
    
    with step(r, 'perception_init') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # The chest is the part the lid is sitting on (a block)
        chest = lid.on
        if chest is None:
            # If not detected as stacked, the chest is the other block
            # We need to identify the cube first to exclude it
            all_blocks = sc.all(kind='block')
            if len(all_blocks) < 2:
                # Only one block seen? Might be just the chest or just the cube.
                # Let's try to find the one closest to the lid.
                chest = sc.find('block', near=lid)
            else:
                # Find the block that is not the cube (cube is further away)
                # Chest is near the lid.
                chest = sc.find('block', near=lid)
        
        if chest is None:
            return s.fail('perception')
        
        # The cube is the other block on the table
        cube = sc.find('block', exclude=[chest])
        if cube is None:
            return s.fail('perception')

    # Calculate hinge position:
    # Chest is rectangular. box.size is (length, width) where length >= width.
    # Based on task: W (8-9.2) > D (5.8-6.6).
    # Thus length = W (box.u) and width = D (box.v).
    # The hinge is at the back edge (the side farthest from the arm's base).
    depth = chest.box.size[1]
    v_axis = chest.box.v
    # The chest center is roughly (0, 0.12). The v_away direction is from front to back.
    # Dot product of v_axis with chest.center tells us if v_axis points generally away from base.
    v_away = v_axis if np.dot(v_axis, chest.center) > 0 else -v_axis
    hinge_xy = chest.center + (depth / 2.0) * v_away
    hinge_xyz = np.r_[hinge_xy, chest.top]

    with step(r, 'open_lid') as s:
        # Grasp the lid by its knob. pick_for on 'lid' handles the knob grasp.
        # We use a dummy place to verify reachability of the starting pose.
        dest_dummy = place_at(lid.center)
        held_lid, why = pick_for(r, lid, dest_dummy)
        if held_lid is None:
            return s.fail(why)
        
        # Open the lid by swinging it back about the hinge.
        # reorient angle is measured from top-down pose (shut = 0).
        # angle > 0 turns the part's top towards the base.
        # To swing the knob (front) away from the base, we need a negative angle.
        # 1.5 radians is ~86 degrees, sufficient for the cube to enter.
        res = reorient(r, held_lid, angle=-1.5, pivot=hinge_xyz)
        if res:
            return s.fail(res)
        
        let_go(r, held_lid)

    with step(r, 'place_cube') as s:
        # Refresh scene to get current positions after lid motion
        sc = see(r)
        cube = sc.find('block', exclude=[chest])
        if cube is None:
            return s.fail('perception')
        
        # Place cube inside the chest. Floor height is given as 4mm thick walls.
        # The reference point of the cube is its underside.
        dest_cube = place_in(chest, cube, floor=0.004)
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why_put = put(r, held_cube, dest_cube)
        if why_put:
            return s.fail(why_put)

    with step(r, 'close_lid') as s:
        # Refresh scene to find the open lid
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Grasp the knob again to swing it shut
        dest_dummy = place_at(lid.center)
        held_lid, why = pick_for(r, lid, dest_dummy)
        if held_lid is None:
            return s.fail(why)
        
        # Close the lid by rotating it back to 0 degrees (flat).
        res = reorient(r, held_lid, angle=0, pivot=hinge_xyz)
        if res:
            return s.fail(res)
            
        let_go(r, held_lid)

    return None
