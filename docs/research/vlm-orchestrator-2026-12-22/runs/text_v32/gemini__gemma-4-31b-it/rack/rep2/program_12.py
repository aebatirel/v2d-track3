from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pick up a magenta plate lying flat and put it into a free slot of a cyan dish rack.
    
    Constraints:
    - Plate diameter (9.5-12 cm) > MAX_GRASP_WIDTH (8 cm).
    - Must grasp the plate by the rim.
    - The dish rack's nearest slot is roughly 24.5-27 cm from the base.
    - Target the nearest slot to avoid knocking out plates in the farther slots.
    """

    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # Plate and Rack are likely identified as 'block' because they don't fit other types.
        # Plate is magenta, lying flat, nearest (15-20cm).
        # Rack is cyan, furthest (24-35cm).
        blocks = sc.all('block')
        if len(blocks) < 2:
            # Fallback to all parts if 'block' filter is too restrictive.
            blocks = sc.parts
        
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Sort by distance from the robot base to distinguish plate from rack.
        blocks_sorted = sorted(blocks, key=lambda p: np.linalg.norm(p.center))
        plate = blocks_sorted[0]
        rack = blocks_sorted[-1]
        
        # Validate distances to avoid misidentification.
        dist_p = np.linalg.norm(plate.center)
        dist_r = np.linalg.norm(rack.center)
        if not (0.1 < dist_p < 0.25) or not (0.2 < dist_r < 0.4):
            return s.fail('perception')
            
        s.note(plate_dist=dist_p, rack_dist=dist_r)

    # 2. Target Planning
    # The rack's row is roughly radial. Use the vector to the rack center as the row direction.
    rack_vec = np.array(rack.center)
    row_dir = rack_vec / np.linalg.norm(rack_vec)
    row_az = math.atan2(row_dir[1], row_dir[0])
    
    # Target the nearest slot center, typically 24.5-27 cm from the base.
    p_slot_near = row_dir * 0.26
    
    # Plate dimensions for placing.
    plate_radius = plate.radius if plate.radius else 0.055
    rack_floor = 0.008
    
    # The plate stands on its edge: the reference point (center) height is floor + radius.
    z_target = rack_floor + plate_radius
    
    # Hover height must clear the rack walls and existing plates. 15 cm is safe.
    z_hover = 0.15
    
    # Target orientation: Plate's axis (diameter) aligned with the row's direction.
    dest = place_at(
        p_slot_near, 
        z=z_target, 
        hover=z_hover, 
        orient=('axis', row_az), 
        descent_speed=sk.get('final_descent_speed_mps', 0.067)
    )

    # 3. Edge Grasping
    # Since diameter > 8cm, we must grasp the rim. 
    # We grasp the rim at the azimuth facing the rack to simplify movement.
    with step(r, 'pick') as s:
        grasp_az = row_az
        # Center the grasp on the rim.
        grasp_center_xy = np.array(plate.center) + plate_radius * np.array([math.cos(grasp_az), math.sin(grasp_az)])
        
        # Jaws must be perpendicular to the radius to grip the rim thickness.
        jaws_az = grasp_az + math.pi / 2
        
        # The reference point for the held object is the center of the plate.
        ref_point = np.array(plate.center)
        
        # Plan a top-down grasp on the rim.
        # Rim width is approx 1.2-1.8 cm; use 2 cm as the target width.
        plan = plan_grasp(
            r, 
            center=grasp_center_xy, 
            width=0.02, 
            top=plate.top, 
            ref=ref_point, 
            az=jaws_az
        )
        
        # Correcting the v2 API call: pick expects a callable (lambda) that returns a GraspPlan.
        held = pick(r, lambda: plan, retries=2)
        if held is None:
            return s.fail('grasp_miss')

    # 4. Putting
    with step(r, 'put') as s:
        # Use compliant descent to slide into the slot without knocking others.
        # Use release_wait_s from sk to ensure stability before letting go.
        wait_time = sk.get('release_wait_s', 0.55)
        why = put(r, held, dest, wait=wait_time, compliant=True)
        if why:
            return s.fail(why)

    # Final check to see if the plate is in place.
    check_in(r, plate.kind, dest)
    
    return None

