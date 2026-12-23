from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pick up a magenta plate lying flat on the table and put it into a free 
    slot of a cyan dish rack, standing on its edge.
    
    The plate's diameter (9.5-12 cm) exceeds the gripper's MAX_GRASP_WIDTH (8 cm), 
    so it must be grasped by the rim.
    """

    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # Both plate and rack are likely to be 'block' or 'cup' (plate's brim).
        # Let's find the plate and rack based on geometry and distance.
        # Plate: lying flat, small height (1.2-1.8 cm), distance 15-20 cm.
        # Rack: standing, larger height (fins 4-5 cm), distance 24-35 cm.
        
        all_parts = sc.parts
        if len(all_parts) < 2:
            return s.fail('perception')
        
        # Distinguish by height and distance
        # Plate height is small; Rack height is larger.
        # Also, Plate is closer to the robot base.
        parts_sorted_by_dist = sorted(all_parts, key=lambda p: np.linalg.norm(p.center))
        
        # Use distance as primary filter, then check height.
        plate = parts_sorted_by_dist[0]
        rack = parts_sorted_by_dist[-1]
        
        dist_p = np.linalg.norm(plate.center)
        dist_r = np.linalg.norm(rack.center)
        
        # Sanity check on distance
        if not (0.1 < dist_p < 0.25) or not (0.2 < dist_r < 0.4):
            # Try to find a better fit if the simplest distance sort fails
            # (e.g. if there's a small block very close to the base)
            plates = [p for p in all_parts if 0.01 < p.top < 0.025 and 0.1 < np.linalg.norm(p.center) < 0.25]
            racks = [p for p in all_parts if p.top > 0.03 and 0.2 < np.linalg.norm(p.center) < 0.4]
            if plates and racks:
                plate, rack = plates[0], racks[0]
            else:
                return s.fail('perception')

        # Plate diameter is roughly 2 * plate.radius.
        # For 'block', radius is half the width.
        plate_radius = plate.radius if plate.radius else (plate.length + plate.width) / 4.0
        plate_thickness = plate.top if plate.top else 0.015
        
        s.note(plate_dist=dist_p, rack_dist=dist_r, plate_radius=plate_radius)

    # 2. Target Planning
    # The dish rack's row is roughly radial from the arm's base.
    rack_vec = np.array(rack.center)
    row_dir = rack_vec / np.linalg.norm(rack_vec)
    row_az = math.atan2(row_dir[1], row_dir[0])
    
    # Target the nearest slot (typically 24.5-27 cm from base) to minimize risk.
    p_slot_near = row_dir * 0.255
    
    # Rack floor is 8mm. Reference point (underside center) of a standing plate
    # is its radius above the floor.
    rack_floor = 0.008
    z_target = rack_floor + plate_radius
    # High hover to clear the rack walls and any existing plates.
    z_hover = 0.18
    
    # Orientation: The plate's diameter (axis) should be aligned with the row direction.
    dest = place_at(
        p_slot_near, 
        z=z_target, 
        hover=z_hover, 
        orient=('axis', row_az), 
        descent_speed=sk.get('final_descent_speed_mps', 0.067)
    )

    # 3. Rim Grasping
    with step(r, 'pick') as s:
        # Grasp the rim on the side nearest to the robot for better reach.
        to_robot = -np.array(plate.center)
        to_robot /= np.linalg.norm(to_robot)
        grasp_az = math.atan2(to_robot[1], to_robot[0])
        
        # Calculate the point on the rim.
        grasp_center_xy = np.array(plate.center) + plate_radius * np.array([math.cos(grasp_az), math.sin(grasp_az)])
        
        # Jaws must be tangent to the rim to grip the thickness (2.5 mm).
        jaws_az = grasp_az + math.pi / 2
        
        # Reference point for the plate lying flat is its center on the table.
        ref_point = np.array([plate.center[0], plate.center[1], 0.0])
        
        # The plate material is 2.5mm thick. We use a small width for the rim grasp.
        rim_thickness = 0.0025
        
        # Plan a top-down grasp on the rim.
        plan = plan_grasp(
            r, 
            center=grasp_center_xy, 
            width=rim_thickness, 
            top=plate_thickness, 
            ref=ref_point, 
            az=jaws_az
        )
        
        held = grab(r, plan)
        if held is None:
            return s.fail('grasp_miss')

    # 4. Putting into Slot
    with step(r, 'put') as s:
        # The plate must stand vertically in the slot.
        # We use compliant descent to allow the plate to slide into the slot's guide.
        wait_time = sk.get('release_wait_s', 0.55)
        why = put(r, held, dest, wait=wait_time, compliant=True)
        if why:
            return s.fail(why)

    # Verify completion.
    check_in(r, plate.kind, dest)
    
    return None

