from lib4 import *

def run(r, sk, **options):
    """
    Task: Put a toy block inside a toy box and replace the lid.
    
    The box is often identified as a 'block' by the perception system. 
    The lid is identified as a 'lid'. 
    The toy block is identified as a 'block'.
    """
    
    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            # Fallback: identify lid as the largest part
            parts = sc.all()
            if not parts:
                return s.fail('perception')
            lid = max(parts, key=lambda p: p.radius)
            s.note(f"Lid not found by kind, using largest part: {lid.kind}")

        # Try multiple distances for place_aside to avoid 'unreachable' failures.
        # The box is 16-20cm from the base; large dists (0.15) can push the lid out of reach.
        dest_lid_aside = None
        for dist in [0.10, 0.07, 0.05]:
            dest_lid_aside = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.04)
            if dest_lid_aside:
                break
        
        if dest_lid_aside is None:
            return s.fail('unreachable')
            
        held_lid, why = pick_for(r, lid, dest_lid_aside)
        if held_lid is None:
            return s.fail(why)
        
        why = put(r, held_lid, dest_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Put the Toy Block in the Box ---
    with step(r, 'put_block') as s:
        sc = see(r)
        parts = sc.all()
        if not parts:
            return s.fail('perception')
        
        # Identification:
        # Lid is the 'lid' part (now aside).
        # Box and Toy are 'block' parts.
        # The box is the larger block; the toy is the smaller block.
        lid_part = sc.find('lid')
        others = [p for p in parts if p != lid_part]
        if len(others) < 2:
            # If lid wasn't found, we need the two largest remaining
            sorted_others = sorted(parts, key=lambda p: p.radius, reverse=True)
            if len(sorted_others) < 2:
                return s.fail('perception')
            box = sorted_others[0]
            toy_block = sorted_others[-1]
        else:
            # Sort non-lid parts by radius
            sorted_others = sorted(others, key=lambda p: p.radius, reverse=True)
            box = sorted_others[0]
            toy_block = sorted_others[-1]
        
        # The block's reference point (underside) goes to the box floor.
        # Box floor is approx 4mm above the table.
        dest_toy = place_at(
            box.center, 
            z=0.004, 
            hover=box.top + 0.03, 
            clear=[(box.center, box.radius, box.top)]
        )
        
        held_toy, why = pick_for(r, toy_block, dest_toy)
        if held_toy is None:
            return s.fail(why)
        
        why = put(r, held_toy, dest_toy)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace the Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        parts = sc.all()
        
        # Re-identify Box and Lid
        lid_part = sc.find('lid')
        others = [p for p in parts if p != lid_part]
        if lid_part is None or not others:
            return s.fail('perception')
            
        box = max(others, key=lambda p: p.radius)
        lid_aside = lid_part
        
        # The lid's plate is a few mm above the rim.
        # The skirt is 7mm deep. 
        # We align the lid's axis with the box's axis for the skirt to fit.
        dest_lid_back = place_on(
            box, 
            lid_aside, 
            depth=0.007, 
            orient=('axis', box.axis)
        )
        
        held_lid, why = pick_for(r, lid_aside, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
        
        # Use compliant=True so the skirt slides into the opening without dragging the box.
        why = put(r, held_lid, dest_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None

