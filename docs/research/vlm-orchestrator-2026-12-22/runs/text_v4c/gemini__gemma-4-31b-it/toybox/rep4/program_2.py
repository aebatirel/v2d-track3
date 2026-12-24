from lib4 import *

def run(r, sk, **options):
    """
    Task: Put a toy block in a toy box and put the lid back on.
    
    Constraints: 
    - Box must not move more than 15mm or turn more than 8deg.
    - Lid must be aligned (plate underside < 2.5mm from rim, level < 3deg).
    
    Scene analysis:
    - Box is ~8cm square, 4-5cm tall. 
    - Lid is square with a knob and a 7mm skirt.
    - Block is a small cube.
    - Box is likely classified as a 'block' (since it's not > 9cm for 'tray').
    - Initial state: Lid is on the box, so the box might be hidden or fused with the lid in perception.
    """

    def get_scene_objects(sc):
        """Identifies the box, lid, and toy block."""
        lid = sc.find('lid')
        blocks = sc.all('block')
        
        # Sort blocks by size to distinguish box from toy block
        sorted_blocks = sorted(blocks, key=lambda b: b.radius if b.radius else 0, reverse=True)
        
        box = None
        toy_block = None
        
        if len(sorted_blocks) >= 2:
            # Largest is likely the box, smallest is the toy block
            box = sorted_blocks[0]
            toy_block = sorted_blocks[-1]
        elif len(sorted_blocks) == 1:
            # Only one block seen; the box might be hidden by the lid
            toy_block = sorted_blocks[0]
            
        return box, lid, toy_block

    # --- Phase 1: Perception & Removing the Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        box, lid, toy_block = get_scene_objects(sc)
        if lid is None:
            return s.fail('perception')
        
        # Place the lid aside on the table.
        # Use a generous distance to ensure it's clear of the box.
        place_lid_aside = place_aside(r, lid, dist=0.15)
        if place_lid_aside is None:
            return s.fail('unreachable')
            
        held_lid, why = pick_for(r, lid, place_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Perception & Putting Block in Box ---
    with step(r, 'put_block_in_box') as s:
        sc = see(r)
        box, lid, toy_block = get_scene_objects(sc)
        
        if box is None or toy_block is None:
            # If the box is still not seen, the lid removal might have shifted it, 
            # or it's just a small block.
            return s.fail('perception')
        
        # The box is a 'block', so place_in (which requires 'tray' or 'cup') won't work.
        # Use place_at at the box center. The floor is 4mm thick.
        # Reference point of block is its underside.
        place_block_in = place_at(box.center, z=0.004, descent_speed=0.01)
        
        held_block, why = pick_for(r, toy_block, place_block_in)
        if held_block is None:
            return s.fail(why)
            
        # Use compliant=True to avoid pushing the box if the block is slightly off-center.
        why = put(r, held_block, place_block_in, compliant=True)
        if why:
            return s.fail(why)

    # --- Phase 3: Replacing the Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        box, lid, _ = get_scene_objects(sc)
        if box is None or lid is None:
            return s.fail('perception')
        
        # Lid alignment:
        # - depth=0.007 for the skirt.
        # - orient=('axis', box.az) to align the square lid with the square box.
        # - Very slow descent and compliant=True to prevent dragging the box.
        place_lid_on = place_on(
            box, 
            lid, 
            depth=0.007, 
            gap=0.0, 
            orient=('axis', box.az), 
            descent_speed=0.005
        )
        
        held_lid, why = pick_for(r, lid, place_lid_on)
        if held_lid is None:
            return s.fail(why)
            
        # compliant=True is critical here to ensure the lid slides into the skirt
        # without applying horizontal force that drags the box.
        why = put(r, held_lid, place_lid_on, wait=0.5, compliant=True)
        if why:
            return s.fail(why)

    return None

