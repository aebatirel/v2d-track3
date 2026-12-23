from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pick up a plate lying flat on the table and put it into a free slot 
    of a dish rack, standing on its edge.

    Strategy:
    1. Perception: Identify the plate (nearest part, 15-20cm) and the dish rack 
       (furthest part, 24-35cm).
    2. Geometry: The rack's row is roughly radial. Use the rack's center to 
       determine the row's azimuth.
    3. Target: Target the nearest slot, which is guaranteed to be free.
    4. Picking: Use pick_for with the target destination. Because the destination 
       requires the plate to be vertical (standing on its edge), pick_for will 
       automatically plan a grasp on the edge of the plate to ensure reachability.
    5. Putting: Use a compliant descent into the slot to avoid knocking other plates
       and to ensure the plate is seated.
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
        
        # Sanity check distances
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
    # 25cm is generally safer for reachability with the SO-101.
    p_slot_near = row_dir * 0.25
    
    # Plate dimensions
    # Plate diameter is 9.5-12 cm.
    plate_radius = plate.radius if plate.radius else 0.055
    
    # The plate stands on its edge in the slot.
    # Reference point (middle of underside) height: rack_floor + plate_radius.
    rack_floor = 0.008
    z_target = rack_floor + plate_radius
    
    # Hover height must clear the rack walls (~6cm).
    # We set it high enough (15cm) to ensure it doesn't knock existing plates.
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

    # 3. Picking
    with step(r, 'pick') as s:
        # pick_for plans a grasp that is compatible with the destination.
        # To put a flat plate vertically, it must grasp the edge.
        held, why = pick_for(r, plate, dest)
        if held is None:
            return s.fail(why)

    # 4. Putting
    with step(r, 'put') as s:
        # compliant=True helps the plate slide into the slot without sticking.
        wait_time = sk.get('release_wait_s', 0.55)
        why = put(r, held, dest, wait=wait_time, compliant=True)
        if why:
            return s.fail(why)

    # Final verification
    check_in(r, plate.kind, dest)
    
    return None
