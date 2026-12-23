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
        # Plate and Rack are likely identified as 'block' as they are not cups/lids/trays.
        blocks = sc.all('block')
        if len(blocks) < 2:
            # Try all parts if 'block' is not specific enough
            blocks = sc.parts
        
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Plate is near (15-20cm), Rack is further (24-35cm).
        blocks_sorted = sorted(blocks, key=lambda p: np.linalg.norm(p.center))
        plate = blocks_sorted[0]
        rack = blocks_sorted[-1]
        
        # Basic validation.
        dist_p = np.linalg.norm(plate.center)
        dist_r = np.linalg.norm(rack.center)
        if not (0.1 < dist_p < 0.25) or not (0.2 < dist_r < 0.4):
            return s.fail('perception')
        
        # Get plate dimensions. 
        # For a plate lying flat, plate.top is its thickness (1.2-1.8 cm).
        plate_thickness = plate.top if plate.top else 0.015
        # plate.radius for a 'block' is half the width.
        plate_radius = plate.radius if plate.radius else (plate.length + plate.width) / 4.0
        
        s.note(plate_dist=dist_p, rack_dist=dist_r, plate_radius=plate_radius, plate_thickness=plate_thickness)

    # 2. Target Planning
    # The dish rack's row is roughly radial from the arm base.
    rack_vec = np.array(rack.center)
    row_dir = rack_vec / np.linalg.norm(rack_vec)
    row_az = math.atan2(row_dir[1], row_dir[0])
    
    # Target the nearest slot (typically 24.5-27 cm) to avoid knocking other plates.
    p_slot_near = row_dir * 0.255
    
    # Rack floor is 8mm. Reference point (underside center) is floor + radius.
    rack_floor = 0.008
    z_target = rack_floor + plate_radius
    # High hover to clear rack walls and existing plates.
    z_hover = 0.15
    
    # Target orientation: Plate's diameter (axis) aligned with the row direction.
    dest = place_at(
        p_slot_near, 
        z=z_target, 
        hover=z_hover, 
        orient=('axis', row_az), 
        descent_speed=sk.get('final_descent_speed_mps', 0.067)
    )

    # 3. Edge Grasping
    with step(r, 'pick') as s:
        # Grasp the rim on the side facing the robot (roughly opposite to row direction).
        grasp_az = row_az + math.pi
        grasp_center_xy = np.array(plate.center) + plate_radius * np.array([math.cos(grasp_az), math.sin(grasp_az)])
        
        # Jaws must be tangent to the rim to grip the thickness.
        jaws_az = grasp_az + math.pi / 2
        
        # Reference point for the plate lying flat is its center at z=0.
        ref_point = np.array([plate.center[0], plate.center[1], 0.0])
        
        # Plan a top-down grasp on the rim.
        # Use the plate's thickness as the target width.
        plan = plan_grasp(
            r, 
            center=grasp_center_xy, 
            width=plate_thickness, 
            top=plate_thickness, 
            ref=ref_point, 
            az=jaws_az
        )
        
        # Use grab(r, plan) for a specific GraspPlan (v2 API).
        held = grab(r, plan)
        if held is None:
            return s.fail('grasp_miss')

    # 4. Putting into Slot
    with step(r, 'put') as s:
        # Use compliant descent to slide the plate into the slot.
        # wait_time ensures the plate is stable before letting go.
        wait_time = sk.get('release_wait_s', 0.55)
        why = put(r, held, dest, wait=wait_time, compliant=True)
        if why:
            return s.fail(why)

    # Verify the plate is in the target area.
    check_in(r, plate.kind, dest)
    
    return None
