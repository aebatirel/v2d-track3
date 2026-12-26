from lib7x import *
import numpy as np

def run(r, sk, **options):
    # Constants
    LID_OPEN_DEG = 110
    LID_OPEN_RAD = np.radians(LID_OPEN_DEG)
    
    # 1. Initial Perception
    with step(r, 'initial_look') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None:
            return s.fail('perception')
        if cube is None:
            # We'll try to find it again later, but it should be there
            pass

    # Establish Lid Geometry
    # lid.normal is a unit xy vector across the long axis (width), which is the depth direction.
    depth_vec_xy = lid.normal
    # Ensure depth_vec_xy points from front to back (away from the robot base)
    if np.dot(depth_vec_xy, lid.center) < 0:
        depth_vec_xy = -depth_vec_xy
    
    depth_vec_3d = np.r_[depth_vec_xy, 0.0]
    
    # Hinge is at the back top edge of the chest.
    # Lid center is middle of the plate. Lid width is the depth of the chest.
    hinge_xy = lid.center + (lid.width / 2.0) * depth_vec_xy
    p_hinge = np.r_[hinge_xy, lid.top]
    
    # The knob is at lid.knob.center. The distance from knob to hinge is L.
    knob_xy_start = lid.knob.center
    L = np.linalg.norm(hinge_xy - knob_xy_start)
    u_knob_to_hinge = (hinge_xy - knob_xy_start) / L
    u_knob_to_hinge_3d = np.r_[u_knob_to_hinge, 0.0]
    
    # Knob height center: center of the ball
    # lid.knob.top is the top of the ball. Ball radius is lid.knob.radius.
    knob_z_center = lid.knob.top - lid.knob.radius

    def get_knob_pos(theta):
        """Calculates knob center position for a given lid angle theta (0 = shut)."""
        # At theta=0: P = P_hinge - L * u_knob_to_hinge
        # At theta=pi/2: P = P_hinge + L * z_unit
        # Correct rotation: The knob moves in the plane defined by u_knob_to_hinge and Z.
        offset = L * np.cos(theta) * u_knob_to_hinge_3d + L * np.sin(theta) * np.r_[0, 0, 1]
        # The distance L is from the knob center projection to the hinge.
        # We must account for the vertical offset of the knob center from the hinge height.
        # The lid is 4mm thick, the hinge is at the top edge.
        return p_hinge - offset + np.r_[0, 0, knob_z_center - lid.top]

    # 2. Open the Lid
    with step(r, 'open_lid') as s:
        p_knob_start = get_knob_pos(0.0)
        # Use azimuths square to the depth vector for a stable grip on the ball
        az_base = np.arctan2(depth_vec_xy[1], depth_vec_xy[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # Ball diameter for grasp: use the measured radius.
        grasp_width = 2 * lid.knob.radius
        plan = plan_grasp(r, p_knob_start[:2], grasp_width, lid.knob.top, 
                          z=knob_z_center, az=az_options, floor=lid.top)
        if not plan.ok:
            return s.fail('unreachable')
            
        # lift=0.0 is critical because it's a hinged lid
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        def open_motion(u):
            theta = LID_OPEN_RAD * u
            return get_knob_pos(theta), held.R()
            
        ok, worst = r.follow(lambda u: open_motion(u)[0], lambda u: open_motion(u)[1], T=5.0)
        if not ok:
            s.note(follow_failed=True)
            
        r.open(held.plan.gap_open)
        r.home()

    # 3. Put the Cube into the Chest
    with step(r, 'find_cube_and_chest') as s:
        sc = see(r)
        # Chest should now be seen as a tray since the lid is open
        chest = sc.find('tray')
        if chest is None:
            # Fallback: find the largest block that isn't our cube
            blocks = sc.all('block')
            if not blocks:
                return s.fail('perception')
            blocks.sort(key=lambda b: b.length * b.width, reverse=True)
            chest = blocks[0]
            cube = blocks[1] if len(blocks) > 1 else None
        else:
            cube = sc.find('block', exclude=[chest])

        if cube is None:
            return s.fail('perception')

    with step(r, 'place_cube') as s:
        # Use place_in for tray; floor is given as 4mm.
        if chest.kind == 'tray':
            dest = place_in(chest, cube, floor=0.004)
        else:
            # Fallback to openings if seen as a block
            ops = openings(chest)
            if not ops:
                return s.fail('perception')
            dest = place_in_opening(chest, ops[0], cube)
            
        # Use 'mid' for a secure grip on the cube
        held, why = pick_for(r, cube, dest, at='mid')
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # 4. Close the Lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # Track lid by ID
        lid_open = sc.get(lid.id)
        if lid_open is None:
            # Fallback if ID tracking failed (e.g. seen as a 'board' now)
            lid_open = sc.find('board', color=lid.color, near=chest.center)
            if lid_open is None:
                lid_open = sc.find('block', color=lid.color, near=chest.center)
                if lid_open is None:
                    return s.fail('perception')
            
        p_knob_open = get_knob_pos(LID_OPEN_RAD)
        az_base = np.arctan2(depth_vec_xy[1], depth_vec_xy[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # Use the same grasp width as before
        plan = plan_grasp(r, p_knob_open[:2], 2 * lid.knob.radius, lid.knob.top, 
                          z=knob_z_center, az=az_options, floor=lid.top)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        def close_motion(u):
            theta = LID_OPEN_RAD * (1.0 - u)
            return get_knob_pos(theta), held.R()
            
        ok, worst = r.follow(lambda u: close_motion(u)[0], lambda u: close_motion(u)[1], T=5.0)
        
        r.open(held.plan.gap_open)
        r.home()

    return None

