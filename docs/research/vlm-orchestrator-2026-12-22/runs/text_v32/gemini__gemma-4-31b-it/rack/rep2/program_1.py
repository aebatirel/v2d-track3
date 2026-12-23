from lib3 import *
import numpy as np
import math

def run(r, sk, **options):
    """
    Task: Pick up a plate lying flat on the table and put it into a free slot 
    of a dish rack, standing on its edge.
    """

    # 1. Perception: Find the plate and the rack
    with step(r, 'perception') as s:
        sc = see(r)
        blocks = sc.all('block')
        if len(blocks) < 2:
            return s.fail('perception')

        # The rack is a large block at az ~0-18 deg, 25-35 cm from base.
        # The plate is at az ~ -55 to -28 deg, 15-20 cm from base.
        # Plates already in the rack are very close to the rack.
        
        # Use azimuth and distance to distinguish the plate from the rack.
        plate = None
        rack = None
        
        # Sort blocks by distance from base
        sorted_blocks = sorted(blocks, key=lambda b: np.linalg.norm(b.center))
        
        # The plate to move is the closest block not in the rack.
        # The rack is likely the largest and furthest.
        rack_candidate = max(blocks, key=lambda b: b.length)
        
        for b in sorted_blocks:
            dist_to_rack = np.linalg.norm(b.center - rack_candidate.center)
            # The plate to move is far from the rack and relatively close to the base.
            if dist_to_rack > 0.10:
                plate = b
                break
        
        rack = rack_candidate
        
        if plate is None or rack is None:
            return s.fail('perception')
        
        s.note(plate=plate.center, rack=rack.center)

    # 2. Calculate the target slot position and orientation
    # The row direction is the rack's long axis.
    row_dir = rack.axis
    # Ensure row_dir points away from the base (radial direction).
    if np.dot(row_dir, rack.center) < 0:
        row_dir = -row_dir
    
    # The nearest slot center is at the end of the row closest to the base.
    # rack.length is the total length of the rack.
    # We offset slightly (1cm) from the edge to hit the center of the first slot.
    p_slot0 = rack.center - (rack.length / 2 - 0.01) * row_dir
    
    # The reference point of the plate is the center of its underside.
    # When standing on its edge, the center is at height: rack_floor + plate_radius.
    rack_floor = 0.008
    plate_radius = plate.radius
    z_target = rack_floor + plate_radius
    
    # We need a high hover height to clear the rack's top walls.
    # Rack top is ~ 8mm + 50mm + 15mm = 7.3cm. 
    # With plate_radius ~ 5-6cm, a hover of 16cm for the reference point
    # puts the bottom of the plate at ~ 10cm, clearing the 7.3cm wall.
    hover_height = 0.16
    
    dest = place_at(
        p_slot0, 
        z=z_target, 
        hover=hover_height, 
        orient=('axis', row_dir), 
        descent_speed=sk.get('final_descent_speed_mps', 0.067)
    )

    # 3. Pick the plate
    with step(r, 'pick') as s:
        # pick_for plans the grasp based on the final Place.
        # For a flat plate to a vertical place, it will grasp the brim.
        held, why = pick_for(r, plate, dest)
        if held is None:
            return s.fail(why)

    # 4. Put the plate into the slot
    with step(r, 'put') as s:
        # We use the release_wait_s from sk to ensure the plate is stable.
        wait_time = sk.get('release_wait_s', 0.55)
        why = put(r, held, dest, wait=wait_time)
        if why:
            return s.fail(why)

    # 5. Final verification
    check_in(r, 'block', dest)
    
    return None
