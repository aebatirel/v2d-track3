from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pick up a magenta plate lying flat and put it into a free slot of a cyan dish rack.
    
    The main challenge is the grasp: the plate is too wide for a central grasp.
    We must grasp the plate by its rim (the edge). 
    Using the lower-level plan_grasp and pick allows us to specify an off-center 
    grasp while maintaining the reference point at the plate's center.
    """

    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        if not sc.parts:
            return s.fail('perception')
        
        # Plate is nearest (15-20cm), Rack is furthest (24-35cm).
        parts_sorted = sorted(sc.parts, key=lambda p: np.linalg.norm(p.center))
        if len(parts_sorted) < 2:
            return s.fail('perception')
        
        plate = parts_sorted[0]
        rack = parts_sorted[-1]
        
        # Sanity check distances to avoid misidentification
        dist_p = np.linalg.norm(plate.center)
        dist_r = np.linalg.norm(rack.center)
        if not (0.1 < dist_p < 0.25) or not (0.2 < dist_r < 0.4):
            return s.fail('perception')
            
        s.note(plate_kind=plate.kind, rack_kind=rack.kind, 
               plate_center=plate.center, rack_center=rack.center)

    # 2. Target Planning
    # The row of slots is roughly radial, pointing away from the arm's base.
    rack_vec = np.array(rack.center)
    row_dir = rack_vec / np.linalg.norm(rack_vec)
    row_az = math.atan2(row_dir[1], row_dir[0])
    
    # Target the nearest slot center (approx 25-26 cm from base).
    # 25.5cm is a reasonable middle ground for the nearest slot.
    p_slot_near = row_dir * 0.255
    
    # Plate dimensions
    # Diameter is 9.5-12 cm.
    plate_radius = plate.radius if plate.radius else 0.05
    
    # The plate stands on its edge in the slot.
    # Reference point (middle of underside/center) height: rack_floor + plate_radius.
    rack_floor = 0.008
    z_target = rack_floor + plate_radius
    
    # Hover height must clear the rack walls (~6-7cm). 
    # 15cm is safe to avoid knocking other plates.
    z_hover = 0.15
    
    # Define the Place for the plate standing in the slot.
    # orient=('axis', row_az) ensures the plate's face is aligned with the row.
    dest = place_at(
        p_slot_near, 
        z=z_target, 
        hover=z_hover, 
        orient=('axis', row_az), 
        descent_speed=sk.get('final_descent_speed_mps', 0.067)
    )

    # 3. Edge Grasping
    # Since the plate is > 8cm (MAX_GRASP_WIDTH), we must grasp the rim.
    # We grasp the edge perpendicular to the row to align the plate's face with the row.
    with step(r, 'pick') as s:
        grasp_az = row_az + math.pi / 2
        # The grasp center is on the rim of the plate.
        grasp_center = np.array(plate.center) + plate_radius * np.array([math.cos(grasp_az), math.sin(grasp_az)])
        
        # 'ref' is the vector from the grasp center to the part's reference point (the plate center).
        ref_vec = -plate_radius * np.array([math.cos(grasp_az), math.sin(grasp_az)])
        
        # Plan the grasp: width of rim is approx 1.2-2cm.
        plan = plan_grasp(
            r, 
            center=grasp_center, 
            width=0.02, 
            top=plate.top, 
            ref=ref_vec, 
            az=grasp_az
        )
        
        # Execute the pick.
        held = pick(r, plan, retries=2)
        if held is None:
            return s.fail('grasp_miss')

    # 4. Putting
    with step(r, 'put') as s:
        # Use compliant descent to slide into the slot and avoid knocking others.
        wait_time = sk.get('release_wait_s', 0.55)
        why = put(r, held, dest, wait=wait_time, compliant=True)
        if why:
            return s.fail(why)

    # Final verification
    check_in(r, plate.kind, dest)
    
    return None

