from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pick up a magenta plate lying flat and put it into a free slot of a cyan dish rack.
    
    The plate's diameter (9.5-12 cm) exceeds the gripper's MAX_GRASP_WIDTH (8 cm), 
    so it must be grasped by the rim.
    """

    # 1. Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # Plate and Rack are likely identified as 'block' since they don't match other kinds.
        blocks = sc.all('block')
        if len(blocks) < 2:
            blocks = sc.parts
        
        if len(blocks) < 2:
            return s.fail('perception')
        
        # Plate is near the base (15-20cm), Rack is further (24-35cm).
        blocks_sorted = sorted(blocks, key=lambda p: np.linalg.norm(p.center))
        plate = blocks_sorted[0]
        rack = blocks_sorted[-1]
        
        # Basic validation.
        dist_p = np.linalg.norm(plate.center)
        dist_r = np.linalg.norm(rack.center)
        if not (0.1 < dist_p < 0.25) or not (0.2 < dist_r < 0.4):
            return s.fail('perception')
        
        # Get plate dimensions.
        plate_radius = plate.radius if plate.radius else 0.055
        s.note(plate_dist=dist_p, rack_dist=dist_r, plate_radius=plate_radius)

    # 2. Target Planning
    # The dish rack's row is roughly radial from the arm base.
    rack_vec = np.array(rack.center)
    row_dir = rack_vec / np.linalg.norm(rack_vec)
    row_az = math.atan2(row_dir[1], row_dir[0])
    
    # Target the nearest slot (typically 24.5-27 cm) to avoid knocking other plates.
    p_slot_near = row_dir * 0.26
    
    rack_floor = 0.008
    # When standing on its edge, the reference point (center) height is floor + radius.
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
        # Grasp the rim on the side facing the rack.
        grasp_az = row_az
        grasp_center_xy = np.array(plate.center) + plate_radius * np.array([math.cos(grasp_az), math.sin(grasp_az)])
        
        # Jaws must be perpendicular to the radius (tangent to the rim) to grip the thickness.
        jaws_az = grasp_az + math.pi / 2
        
        # IMPORTANT: ref must be a 3D point (x, y, z). Plate is lying flat on the table.
        ref_point = np.r_[plate.center, 0.0]
        
        # Plan a top-down grasp on the rim.
        # Rim is thin (~2.5mm), width=0.02 (2cm) is a safe closure target for the gripper.
        plan = plan_grasp(
            r, 
            center=grasp_center_xy, 
            width=0.02, 
            top=plate.top, 
            ref=ref_point, 
            az=jaws_az
        )
        
        # use pick(r, plan) from v2 to execute the custom grasp plan.
        held = pick(r, plan, retries=2)
        if held is None:
            return s.fail('grasp_miss')

    # 4. Putting into Slot
    with step(r, 'put') as s:
        # Use compliant descent to slide the plate into the slot without knocking others.
        # release_wait_s ensures the plate is stable before letting go.
        wait_time = sk.get('release_wait_s', 0.55)
        why = put(r, held, dest, wait=wait_time, compliant=True)
        if why:
            return s.fail(why)

    # Verify the plate is in the target area.
    check_in(r, plate.kind, dest)
    
    return None

