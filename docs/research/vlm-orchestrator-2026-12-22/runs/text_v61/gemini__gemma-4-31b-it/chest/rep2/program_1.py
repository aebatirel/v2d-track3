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
    # Chest front faces the base, so the hinge is on the far side of the v-axis.
    depth = chest.box.size[1]
    v_axis = chest.box.v
    # The hinge is at the back edge: center + (depth/2) * v_axis, adjusted for orientation
    hinge_xy = chest.center + (depth / 2.0) * np.sign(np.dot(v_axis, chest.center)) * v_axis
    hinge_xyz = np.r_[hinge_xy, chest.top]

    with step(r, 'open_lid') as s:
        # We target the knob for the grasp
        dest_knob = place_at(lid.knob.center)
        held_lid, why = pick_for(r, lid, dest_knob)
        if held_lid is None:
            return s.fail(why)
        
        # Open the lid by rotating it about the hinge.
        # Based on reorient definition: positive angle tilts the part's top towards the base.
        # With the arm in front, tilting the knob (front) towards the base moves it up and back.
        # Angle 1.5 rad is ~86 degrees, which is sufficient to open the chest.
        res = reorient(r, held_lid, angle=1.5, pivot=hinge_xyz)
        if res:
            return s.fail(res)
        
        # Release the lid and fold arm away
        r.let_go()
        r.home()

    with step(r, 'place_cube') as s:
        # Refresh scene to find updated positions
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
        # Refresh scene to find the open lid's knob position
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        dest_knob = place_at(lid.knob.center)
        held_lid, why = pick_for(r, lid, dest_knob)
        if held_lid is None:
            return s.fail(why)
        
        # Close the lid by rotating it back to 0 degrees.
        res = reorient(r, held_lid, angle=0, pivot=hinge_xyz)
        if res:
            return s.fail(res)
            
        r.let_go()
        r.home()

    return None

