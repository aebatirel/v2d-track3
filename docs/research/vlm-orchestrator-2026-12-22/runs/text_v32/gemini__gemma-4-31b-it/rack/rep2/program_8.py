from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pick up a plate lying flat on the table and put it into a free slot 
    of a dish rack, standing on its edge.
    
    Strategy:
    1. Identify the plate (nearest part, 15-20cm) and the rack (furthest part, 24-35cm).
    2. The plate is a thin disc; a standard pick_for often fails with 'too_wide' 
       because it tries to grasp the diameter. Instead, we grasp the plate by its edge.
    3. Calculate the row's direction (radial from base) and target the nearest slot.
    4. Use plan_grasp and grab to pick up the plate's edge.
    5. Shift the destination coordinate to account for the edge-grasp offset.
    6. Put the plate vertically into the slot with compliance.
    """

    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        if not sc.parts:
            return s.fail('perception')
        
        # Plate is nearest (15-20cm), Rack is furthest (24-35cm).
        # Sort parts by distance from base.
        parts_sorted = sorted(sc.parts, key=lambda p: np.linalg.norm(p.center))
        if len(parts_sorted) < 2:
            return s.fail('perception')
        
        plate = parts_sorted[0]
        rack = parts_sorted[-1]
        
        # Sanity check: plate should be ~15-20cm, rack ~24-35cm.
        dist_p = np.linalg.norm(plate.center)
        dist_r = np.linalg.norm(rack.center)
        if not (0.1 < dist_p < 0.25) or not (0.2 < dist_r < 0.4):
            return s.fail('perception')
            
        s.note(plate_kind=plate.kind, rack_kind=rack.kind, 
               plate_center=plate.center, rack_center=rack.center)

    # 2. Geometry and Target Planning
    # The row of slots is roughly radial, pointing away from the arm's base.
    rack_vec = np.array(rack.center)
    row_dir = rack_vec / np.linalg.norm(rack_vec)
    row_az = math.atan2(row_dir[1], row_dir[0])
    
    # Target the nearest slot center (approx 25.5 cm from base).
    p_slot_near = row_dir * 0.255
    
    # Plate dimensions
    plate_radius = plate.radius if plate.radius else 0.055
    plate_dia = 2 * plate_radius
    
    # The plate stands on its edge. The reference point (center of underside/disc)
    # will be at height: rack_floor + radius.
    rack_floor = 0.008
    z_target = rack_floor + plate_radius
    
    # Hover height: Bottom edge must clear rack walls (~6cm).
    # z_bottom = z_ref - radius. We want z_bottom > 0.06.
    # Use sk for better estimation: hover_clearance_over_dish_height * plate_dia.
    hover_offset = sk.get('hover_clearance_over_dish_height', 0.114) * plate_dia
    z_hover = rack_floor + plate_dia + hover_offset
    
    # 3. Grasping the plate by the edge
    # To avoid 'too_wide' (diameter > 8cm), we grab the edge of the plate.
    # We grasp the edge that is aligned with the row (the far edge).
    grasp_az = row_az 
    grasp_center = np.array(plate.center) + plate_radius * np.array([math.cos(grasp_az), math.sin(grasp_az)])
    
    with step(r, 'pick') as s:
        # Use a narrow grasp width for the plate's thickness (~2.5mm).
        # We use 1cm to be safe and allow the jaws to close.
        try:
            plan = plan_grasp(r, grasp_center, 0.01, plate.top)
            held = grab(r, plan)
            if not held:
                return s.fail('grasp_miss')
        except Exception as e:
            return s.fail(f'pick_error: {str(e)}')

    # 4. Putting the plate into the slot
    # Since we grasped the edge, 'held' thinks the part center is at the grasp_center.
    # To place the actual plate center at p_slot_near, we shift the destination.
    shifted_xy = p_slot_near + plate_radius * np.array([math.cos(grasp_az), math.sin(grasp_az)])
    
    dest = place_at(
        shifted_xy, 
        z=z_target, 
        hover=z_hover, 
        orient=('axis', row_az), 
        descent_speed=sk.get('final_descent_speed_mps', 0.067)
    )

    with step(r, 'put') as s:
        wait_time = sk.get('release_wait_s', 0.55)
        # compliant=True allows the plate to slide into the slot.
        why = put(r, held, dest, wait=wait_time, compliant=True)
        if why:
            return s.fail(why)

    # Final verification
    check_in(r, plate.kind, dest)
    
    return None

