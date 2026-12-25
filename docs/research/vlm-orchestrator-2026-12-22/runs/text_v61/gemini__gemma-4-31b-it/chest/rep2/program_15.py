from lib61 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    Steps:
    1. Open the hinged lid of the chest by its knob.
    2. Put the cube that lies on the table into the chest.
    3. Swing the lid shut.
    """
    
    # Constants from task description
    CHEST_FLOOR = 0.004  # Walls and floor are 4mm thick
    PLATE_THICKNESS = 0.004
    
    # The lid swings 'up and back' (away from the base).
    # reorient angle: > 0 turns the part's top towards the base.
    # When shut, lid top is +Z. 
    # When open (e.g., 90 deg), lid top is facing the base (-X).
    # Therefore, to open the lid, we need a POSITIVE angle.
    LID_OPEN_ANGLE_DEG = 70 
    LID_OPEN_ANGLE_RAD = np.deg2rad(LID_OPEN_ANGLE_DEG)
    
    # --- Phase 1: Perception and Lid Geometry ---
    with step(r, 'perception_init') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')
        
        if lid.box is None:
            return s.fail('perception')
            
        # The chest faces the arm. lid.box.v is the unit vector along the width (depth axis).
        # v_away should point from the base to the back of the chest.
        v_away = lid.box.v if np.dot(lid.box.v, lid.center) > 0 else -lid.box.v
        
        # Lid depth is the smaller dimension (width of the lid box).
        lid_depth = lid.box.size[1]
        # Hinge is along the back top edge (farthest from base).
        hinge_xy = lid.center + (lid_depth / 2.0) * v_away
        
        # Hinge z is the height of the chest walls.
        hinge_z = lid.knob.base_top - PLATE_THICKNESS if lid.knob else lid.top - PLATE_THICKNESS
        hinge_xyz = np.r_[hinge_xy, hinge_z]
        
        # Initial knob position for closing reference.
        knob_xy = lid.knob.center if lid.knob else lid.center
        v_hinge_to_knob = knob_xy - hinge_xy
        dist_hinge_to_knob = np.linalg.norm(v_hinge_to_knob)
        
        # Target knob position when open for pick_for.
        # The angle is positive (towards base), so we rotate around the hinge.
        # X_new = hinge_x + dist * cos(theta) where theta is measured from the shut pose.
        # But we just need a reachable point near the open pose.
        theta = LID_OPEN_ANGLE_RAD 
        # The rotation is about the hinge axis (roughly perpendicular to v_away).
        # The knob moves in the plane defined by v_away and Z.
        knob_open_xy = hinge_xy + v_hinge_to_knob * np.cos(theta)
        knob_open_z = hinge_z + dist_hinge_to_knob * np.sin(theta)
        
        s.note(hinge_xyz=hinge_xyz, v_away=v_away, knob_open_xyz=np.r_[knob_open_xy, knob_open_z])

    # --- Phase 2: Open the Lid ---
    with step(r, 'open_lid') as s:
        # Use the open position to help pick_for find a compatible grasp.
        dest_open = place_at(knob_open_xy, z=knob_open_z)
        
        held_lid, why = pick_for(r, lid, dest_open)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid open about the hinge axis.
        # angle > 0 turns top towards base, which is the open pose.
        res = reorient(r, held_lid, angle=LID_OPEN_ANGLE_RAD, pivot=hinge_xyz)
        if res:
            return s.fail(res)
        
        # Let go and move the arm away.
        why_put = put(r, held_lid, dest_open)
        if why_put:
            return s.fail(why_put)

    # --- Phase 3: Put the Cube into the Chest ---
    with step(r, 'place_cube') as s:
        sc = see(r)
        # With the lid open, the chest should be identified as a tray.
        chest = sc.find('tray')
        if chest is None:
            # Fallback: if it's still a block, identify the larger block as the chest.
            blocks = sc.all(kind='block')
            if blocks and len(blocks) >= 2:
                blocks_sorted = sorted(blocks, key=lambda b: b.length, reverse=True)
                chest = blocks_sorted[0]
                cube = blocks_sorted[1]
            else:
                return s.fail('perception')
        else:
            cube = sc.find('block', exclude=[chest])
            if cube is None:
                return s.fail('perception')
        
        # Place cube inside the chest.
        if chest.kind == 'tray':
            dest_cube = place_in(chest, cube, floor=CHEST_FLOOR)
        else:
            # If chest is a block, use its center as the target.
            dest_cube = place_at(chest.center, z=CHEST_FLOOR)
            
        held_cube, why = pick_for(r, cube, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why_put = put(r, held_cube, dest_cube)
        if why_put:
            return s.fail(why_put)

    # --- Phase 4: Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Re-find the lid (now in the open pose).
        lid_open = sc.find('lid')
        if lid_open is None:
            # Search for a block near the previous open position.
            lid_open = sc.find('block', near=knob_open_xy)
            if lid_open is None:
                return s.fail('perception')
        
        # Target position for the knob when shut.
        dest_shut = place_at(knob_xy, z=lid.knob.base_top if lid.knob else lid.top)
        
        held_lid, why = pick_for(r, lid_open, dest_shut)
        if held_lid is None:
            return s.fail(why)
        
        # Swing lid shut back to flat. 
        # Since it's currently open (70 deg), we rotate it -70 deg relative to current.
        res = reorient(r, held_lid, angle=-LID_OPEN_ANGLE_RAD, pivot=hinge_xyz)
        if res:
            return s.fail(res)
            
        why_put = put(r, held_lid, dest_shut)
        if why_put:
            return s.fail(why_put)

    return None
