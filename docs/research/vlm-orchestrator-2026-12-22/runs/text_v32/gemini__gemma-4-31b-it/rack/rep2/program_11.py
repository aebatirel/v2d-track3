from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pick up a magenta plate lying flat and put it into a free slot of a cyan dish rack.
    
    The plate is too wide for a central grasp (diameter 9.5-12 cm > MAX_GRASP_WIDTH 8 cm),
    so we must grasp it by the rim using the lower-level plan_grasp/pick API.
    """

    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # Plate is nearest (15-20cm), Rack is furthest (24-35cm).
        # Both are likely classified as 'block' since they are not cups or trays.
        parts = sc.all('block')
        if len(parts) < 2:
            # Fallback: just take any parts if 'block' filter is too strict
            parts = sc.parts
        
        if len(parts) < 2:
            return s.fail('perception')
        
        # Sort by distance from the base
        parts_sorted = sorted(parts, key=lambda p: np.linalg.norm(p.center))
        plate = parts_sorted[0]
        rack = parts_sorted[-1]
        
        # Sanity check distance
        dist_p = np.linalg.norm(plate.center)
        dist_r = np.linalg.norm(rack.center)
        if not (0.1 < dist_p < 0.25) or not (0.2 < dist_r < 0.4):
            # If sorting by distance fails, the scene might be unusual
            return s.fail('perception')
            
        s.note(plate_dist=dist_p, rack_dist=dist_r)

    # 2. Target Planning
    # The row of slots is roughly radial, pointing away from the arm's base.
    rack_vec = np.array(rack.center)
    row_dir = rack_vec / np.linalg.norm(rack_vec)
    row_az = math.atan2(row_dir[1], row_dir[0])
    
    # Target the nearest slot center (roughly 25-27 cm from base).
    # We'll use a value in the middle of the range.
    p_slot_near = row_dir * 0.26
    
    # Plate dimensions
    plate_radius = plate.radius if plate.radius else 0.05
    rack_floor = 0.008
    # Plate stands on its edge: reference point (center) height = floor + radius.
    z_target = rack_floor + plate_radius
    
    # Hover height must clear the rack walls (fins are 4-5cm, walls 8-15mm higher).
    # 15cm is safe and avoids knocking other plates.
    z_hover = 0.15
    
    # Orientation: "its axis within 30 degrees of the row's direction".
    # For a plate, 'axis' is the diameter. We want diameter || row_dir.
    dest = place_at(
        p_slot_near, 
        z=z_target, 
        hover=z_hover, 
        orient=('axis', row_az), 
        descent_speed=sk.get('final_descent_speed_mps', 0.067)
    )

    # 3. Edge Grasping
    # We grasp the rim at the point along the row axis. 
    # This makes the diameter through that point the plate's 'axis'.
    with step(r, 'pick') as s:
        # Grasp point on the rim along the row direction.
        grasp_az = row_az 
        grasp_center_xy = np.array(plate.center) + plate_radius * np.array([math.cos(grasp_az), math.sin(grasp_az)])
        
        # Grasp azimuth (jaws direction) is perpendicular to the radius.
        jaws_az = grasp_az + math.pi / 2
        
        # The reference point 'ref' must be a 3D point.
        # The plate is lying flat on the table, so its center is at z=0.
        ref_point = np.array([plate.center[0], plate.center[1], 0.0])
        
        # Plan a top-down grasp on the rim. 
        # Plate thickness (rim width) is approx 1.2-1.8 cm.
        plan = plan_grasp(
            r, 
            center=grasp_center_xy, 
            width=0.02, 
            top=plate.top, 
            ref=ref_point, 
            az=jaws_az
        )
        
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
