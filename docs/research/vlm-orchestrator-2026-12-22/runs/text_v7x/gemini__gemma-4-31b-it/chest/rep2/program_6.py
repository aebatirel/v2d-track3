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
        # Cube might be obscured or not yet seen, but usually is there

    # Determine Lid Geometry
    # lid.center is the knob center. lid.normal is the unit vector across the long side (depth).
    # The chest's front faces the arm. The hinge is at the back.
    # Ensure lid.normal points from front to back.
    depth_vec = lid.normal
    if np.dot(depth_vec, lid.center) < 0:
        depth_vec = -depth_vec
    
    # The knob is approx 1 cm from the front edge. Lid total depth is lid.width.
    # Distance from knob to hinge is approx lid.width - 0.01.
    dist_knob_to_hinge = lid.width - 0.01
    hinge_xy = lid.center + dist_knob_to_hinge * depth_vec
    p_hinge = np.r_[hinge_xy, lid.top]
    
    # Vector from hinge to knob when shut (theta=0)
    v_shut = -dist_knob_to_hinge * np.r_[depth_vec, 0]
    # Vector from hinge to knob when vertical (theta=pi/2)
    v_up = np.r_[0, 0, dist_knob_to_hinge]
    
    def get_knob_pos(theta):
        """Calculates knob center position for a given lid angle theta (0 = shut)."""
        return p_hinge + np.cos(theta) * v_shut + np.sin(theta) * v_up

    # 2. Open the Lid
    with step(r, 'open_lid') as s:
        p_knob_start = get_knob_pos(0)
        # Grasp azimuth: square to the depth vector
        az_base = np.arctan2(depth_vec[1], depth_vec[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # Grasp the knob (ball)
        plan = plan_grasp(r, p_knob_start[:2], 2 * lid.knob.radius, lid.knob.top, 
                          z=p_knob_start[2], az=az_options, floor=lid.top)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Open the lid using a few move_line segments for robustness
        for theta in np.linspace(0, LID_OPEN_RAD, 5):
            r.move_line(get_knob_pos(theta), held.R(), T=1.0)
            
        r.open(held.plan.gap_open)
        r.home()

    # 3. Put the Cube into the Chest
    with step(r, 'find_cube_and_chest') as s:
        sc = see(r)
        # The chest should be a tray, block or cup near the original lid position
        chest = sc.find('tray', near=lid.center)
        if chest is None:
            chest = sc.find('cup', near=lid.center)
        if chest is None:
            chest = sc.find('block', near=lid.center, exclude=[sc.find('block', exclude=[])]) 
            # This exclude is tricky; just find the block near the chest center
            blocks = sc.all('block')
            best_chest = None
            min_d = 0.1
            for b in blocks:
                d = np.linalg.norm(b.center - lid.center)
                if d < min_d:
                    min_d = d
                    best_chest = b
            chest = best_chest

        cube = sc.find('block', exclude=[chest])
        if cube is None or chest is None:
            return s.fail('perception')

    with step(r, 'place_cube') as s:
        # Place the cube inside the chest. Use a simplified destination if tray logic fails.
        if chest.kind == 'tray':
            dest = place_in(chest, cube, floor=0.004)
        elif chest.kind == 'cup':
            dest = place_in(chest, cube, floor=0.004)
        else:
            # If seen as a block, place at its center slightly above floor
            dest = place_at(chest.center, z=0.004)
            
        # Try picking for the destination. If unreachable, try a different grip height.
        held, why = pick_for(r, cube, dest, at='mid')
        if held is None:
            held, why = pick_for(r, cube, dest, at='top')
            if held is None:
                return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # 4. Close the Lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        # The lid is now open and might have changed kind
        lid_open = sc.get(lid.id)
        if lid_open is None:
            lid_open = sc.find('block', color=lid.color, near=lid.center)
            if lid_open is None:
                lid_open = sc.find('board', color=lid.color, near=lid.center)
        
        if lid_open is None:
            return s.fail('perception')
            
        p_knob_open = get_knob_pos(LID_OPEN_RAD)
        az_base = np.arctan2(depth_vec[1], depth_vec[0])
        az_options = [az_base + np.pi/2, az_base - np.pi/2]
        
        # Grasp the knob again
        plan = plan_grasp(r, p_knob_open[:2], 2 * lid.knob.radius, lid.knob.top, 
                          z=p_knob_open[2], az=az_options, floor=lid.top)
        if not plan.ok:
            return s.fail('unreachable')
            
        held, why = pick(r, lambda attempt: plan, retries=1, lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
            
        # Close the lid using a few move_line segments
        for theta in np.linspace(LID_OPEN_RAD, 0, 5):
            r.move_line(get_knob_pos(theta), held.R(), T=1.0)
            
        r.open(held.plan.gap_open)
        r.home()

    return None

