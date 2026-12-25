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
        
        # The chest is the block the lid is sitting on
        chest = lid.on
        if chest is None:
            # Fallback: find the block nearest to the lid
            chest = sc.find('block', near=lid)
            if chest is None:
                return s.fail('perception')
        
        # The cube is the other block in the scene
        cube = sc.find('block', exclude=[chest])
        if cube is None:
            return s.fail('perception')

    # Calculate hinge position
    # Chest is a rectangular block. box.u is length (width), box.v is width (depth).
    # Chest front faces the base, so the hinge is on the far side of the depth axis.
    depth = chest.box.size[1]
    v_axis = chest.box.v
    # The hinge is at the back edge. The back edge is the one farthest from the base.
    # Use the sign of the dot product with chest.center to determine which way box.v points.
    v_away = v_axis if np.dot(v_axis, chest.center) > 0 else -v_axis
    hinge_xy = chest.center + (depth / 2.0) * v_away
    hinge_xyz = np.r_[hinge_xy, chest.top]

    with step(r, 'open_lid') as s:
        # To open the lid, we need to grasp it (the knob) and rotate it about the hinge.
        # Use a dummy place for pick_for to ensure reachability of the grasp.
        dest_dummy = place_at(lid.center)
        held_lid, why = pick_for(r, lid, dest_dummy)
        if held_lid is None:
            return s.fail(why)
        
        # Open the lid by rotating it about the hinge.
        # angle > 0 turns the part's top towards the base.
        # With the arm in front, the knob (front) must move away from the base to open.
        # Therefore, angle should be negative.
        res = reorient(r, held_lid, angle=-1.5, pivot=hinge_xyz)
        if res:
            return s.fail(res)
        
        let_go(r)
        r.home()

    with step(r, 'place_cube') as s:
        # Refresh scene to find current positions
        sc = see(r)
        cube = sc.find('block', exclude=[chest])
        if cube is None:
            return s.fail('perception')
        
        # Place cube inside the chest.
        # The floor of the chest is 4mm thick.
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
        
        # Grasp the knob again to close it
        dest_dummy = place_at(lid.center)
        held_lid, why = pick_for(r, lid, dest_dummy)
        if held_lid is None:
            return s.fail(why)
        
        # Close the lid by rotating it back to 0 degrees.
        res = reorient(r, held_lid, angle=0, pivot=hinge_xyz)
        if res:
            return s.fail(res)
            
        let_go(r)
        r.home()

    return None
