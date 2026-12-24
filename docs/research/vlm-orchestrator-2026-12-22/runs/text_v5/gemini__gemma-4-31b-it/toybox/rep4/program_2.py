from lib5 import *

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    The box is not detected directly because the lid covers it.
    The lid is on the box, so the box's position and orientation 
    can be inferred from the lid's.
    """
    
    # Step 1: Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        block = sc.find('block')
        
        if lid is None or block is None:
            return s.fail('perception')
        
        # The box is underneath the lid.
        # Its center and azimuth are the same as the lid's (since they are lined up).
        # The lid's reference point is the middle of its plate's underside.
        # The plate's underside sits on the box's rim.
        box_center = lid.center
        box_az = lid.az
        # The lid's plate_top is the top surface of the plate. 
        # The plate is 4mm thick, so the rim height is plate_top - 0.004.
        box_rim_height = lid.plate_top - 0.004
        
    # Step 2: Remove the lid
    with step(r, 'remove_lid') as s:
        # Place the lid aside. Use a generous distance to keep it clear.
        lid_aside_place = place_aside(r, lid, dist=0.15)
        if lid_aside_place is None:
            return s.fail('unreachable')
            
        # pick_for will grasp the lid by its knob.
        held_lid, why = pick_for(r, lid, lid_aside_place)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, lid_aside_place)
        if why:
            return s.fail(why)
            
    # Step 3: Put the toy block into the box
    with step(r, 'put_block_in') as s:
        # Since the box isn't a 'tray' object in the scene, use place_at.
        # Toy box floor is 4mm thick.
        block_dest = place_at(box_center, z=0.004, hover=0.06)
        
        held_block, why = pick_for(r, block, block_dest)
        if held_block is None:
            return s.fail(why)
            
        # Lower the block into the box.
        why = put(r, held_block, block_dest)
        if why:
            return s.fail(why)
            
    # Step 4: Put the lid back on the box
    with step(r, 'replace_lid') as s:
        # Re-see the lid in its new position.
        sc_new = see(r)
        lid_now = sc_new.get(lid)
        if lid_now is None:
            return s.fail('perception')
            
        # Target: the box rim height, aligned with the box's original azimuth.
        # Using orient=('faces', box_az) aligns the square plate with the box.
        lid_on_place = place_at(
            box_center, 
            z=box_rim_height, 
            orient=('faces', box_az), 
            hover=0.06
        )
        
        held_lid_back, why = pick_for(r, lid_now, lid_on_place)
        if held_lid_back is None:
            return s.fail(why)
            
        # Use compliant=True to ensure the lid slides into the skirt lead-in 
        # without pushing the box across the table.
        why = put(r, held_lid_back, lid_on_place, compliant=True)
        if why:
            return s.fail(why)
            
    return None
