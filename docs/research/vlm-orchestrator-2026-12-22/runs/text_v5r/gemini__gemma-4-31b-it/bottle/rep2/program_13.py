from lib5 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Remove a cube from a coaster, then stand a bottle upright on the coaster, neck up.
    
    Strategy:
    1. Perception: Find coaster (disc), cube (block on disc), and bottle (longest block).
    2. Clear Cube: Pick the cube (grasping high to avoid coaster interference) and move it aside.
    3. Stand Bottle:
       - Identify the foot of the bottle by analyzing the radius of its two ends.
       - Pick the bottle and carry it over the coaster.
       - Use reorient to pivot the bottle about its foot to a vertical position.
       - Lower it carefully onto the coaster and release.
    """

    # --- Phase 1: Perception ---
    with step(r, 'perception') as s:
        sc = see(r)
        
        # Find the coaster
        coaster = sc.find('disc')
        if coaster is None:
            # Fallback: search for a round block as the coaster
            blocks = sc.all('block')
            for b in blocks:
                if b.box and b.box.shape == 'round' and b.length < 0.1:
                    coaster = b
                    break
        
        if coaster is None:
            return s.fail('perception')

        coaster_center = coaster.center
        coaster_top = coaster.top

        # Find the cube: block nearest the coaster, ideally on it
        cube = sc.find('block', near=coaster_center, within=0.05)
        
        # Find the bottle: the longest block that isn't the cube
        blocks = sc.all('block')
        bottle = None
        if blocks:
            sorted_blocks = sorted(blocks, key=lambda b: b.length, reverse=True)
            for b in sorted_blocks:
                if b != cube:
                    bottle = b
                    break
        
        if cube is None or bottle is None:
            return s.fail('perception')

    # --- Phase 2: Clear the Cube ---
    with step(r, 'clear_cube') as s:
        # Place the cube aside
        dest_cube = place_aside(r, cube, 0.15, scene=sc)
        if dest_cube is None:
            return s.fail('unreachable')
            
        # Grasp high ('top') to ensure the jaws are clear of the coaster surface
        held_cube, why = pick_for(r, cube, dest_cube, at='top')
        if held_cube is None:
            return s.fail(why)
            
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # --- Phase 3: Stand the Bottle ---
    with step(r, 'stand_bottle') as s:
        # Refresh perception to update bottle and coaster state
        sc = see(r)
        bottle = sc.get(bottle)
        if bottle is None:
            blocks = sc.all('block')
            if not blocks: return s.fail('perception')
            bottle = max(blocks, key=lambda b: b.length)

        # 1. Determine the foot of the bottle (the wider end)
        u_axis = bottle.axis
        center_xy = np.array(bottle.center)
        P = bottle.P
        
        # Split points into two halves along the bottle's axis
        p_plus = [p for p in P if np.dot(p[:2] - center_xy, u_axis) > 0]
        p_minus = [p for p in P if np.dot(p[:2] - center_xy, u_axis) < 0]
        
        def get_avg_radius(pts):
            if not pts: return 0.0
            # 2D distance from point to axis: |(p-c) x u|
            radii = [abs((p[0]-center_xy[0])*u_axis[1] - (p[1]-center_xy[1])*u_axis[0]) for p in pts]
            return np.mean(radii)
            
        # The foot is the end of the body (wider part). 
        # The neck is the narrower part.
        # foot_dir is the unit vector from center towards the foot.
        foot_dir = u_axis if get_avg_radius(p_plus) > get_avg_radius(p_minus) else -u_axis
        
        # 2. Pick and align the bottle
        # Target location for the foot is the center of the coaster
        dest_bottle = place_at(coaster_center, z=coaster_top)
        
        # We use a specific azimuth to make the reorient logic predictable
        target_az = 0.0 
        held_bottle, why = pick_for(r, bottle, dest_bottle, orient=('axis', target_az))
        if held_bottle is None:
            return s.fail(why)
            
        # Carry the bottle over the coaster
        carry(r, held_bottle, dest_bottle, turn=target_az, height=0.1)
        
        # 3. Calculate the current foot position in world frame
        # The robot aligned the bottle's long axis (u_axis) to target_az.
        # We need to know if the foot is now at +x or -x.
        s_foot = np.dot(foot_dir, u_axis) # 1.0 if foot is along u_axis, -1.0 if opposite
        
        # Current orientation vector (target_az = 0 -> [1, 0])
        u_current = np.array([math.cos(target_az), math.sin(target_az)])
        foot_dir_current = s_foot * u_current
        
        # Position of the foot relative to the held part's reference point
        # The reference point is the middle of the underside.
        pos_now = held_bottle.where(r)
        foot_pos = pos_now + foot_dir_current * (bottle.length / 2.0)
        
        # 4. Reorient to stand the bottle up
        # To stand it neck up, we pivot around the foot.
        # Angle: pi/2 rotates the part from horizontal to vertical.
        # We check the direction of the foot to decide the sign of the angle.
        # If foot is at +x, positive pitch (top towards base) tilts foot down.
        # Actually, the SO-101 pitch usually tilts the part's head towards the base.
        # We'll try pi/2 if foot is 'distal' (away from base) and -pi/2 if 'proximal'.
        angle = math.pi / 2 if foot_dir_current[0] > 0 else -math.pi / 2
        
        why = reorient(r, held_bottle, angle, 
                       pivot=foot_pos, 
                       to=np.r_[coaster_center, coaster_top], 
                       keep_above=0.01)
        if why:
            return s.fail(why)
            
        # 5. Final placement
        # Use lower to ensure a precise vertical descent
        lower(r, held_bottle, dest_bottle, speed=0.01)
        let_go(r, held_bottle)

    return None

