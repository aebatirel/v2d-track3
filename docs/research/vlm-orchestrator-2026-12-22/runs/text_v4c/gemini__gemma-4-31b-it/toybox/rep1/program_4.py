import numpy as np
import math
from lib4 import *

def run(r, sk, **options):
    """
    Task: Put a toy block inside a toy box and replace the lid.
    The lid must be removed first, the block placed inside, and the lid replaced
    without dragging the box.
    """

    # --- Phase 1: Remove the Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            # Fallback: the lid is typically the largest part at the start
            all_parts = sc.all()
            if not all_parts:
                return s.fail('perception')
            lid = max(all_parts, key=lambda p: p.radius)
            s.note(f"Lid not found by kind, using largest part: {lid.kind}")

        # Try a few distances to find a reachable and clear spot for the lid
        dest_lid_aside = None
        for dist in [0.08, 0.06, 0.10]:
            # Reduced clear_r to be less restrictive, but enough to avoid the box
            dest_lid_aside = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.03)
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
        # The box and the toy block are both likely to be seen as 'block' or 'tray'
        candidates = sc.all(kind=None) # All seen parts
        # The lid is now aside, let's filter it out
        lid_part = sc.find('lid')
        others = [p for p in candidates if p != lid_part]
        
        if len(others) < 2:
            return s.fail('perception')
        
        # The box is significantly larger than the toy block
        # Sort by size (radius or length) to distinguish
        sorted_others = sorted(others, key=lambda p: p.radius, reverse=True)
        box = sorted_others[0]
        toy_block = sorted_others[-1]
        
        # Target: center of the box, bottom floor (approx 4mm above table)
        # We set a clear hover to avoid hitting the box rim
        dest_toy = place_at(
            box.center, 
            z=0.004, 
            hover=box.top + 0.05, 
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
        lid_part = sc.find('lid')
        
        # Re-identify the box (largest remaining part)
        candidates = sc.all()
        others = [p for p in candidates if p != lid_part]
        if not others:
            return s.fail('perception')
        box = max(others, key=lambda p: p.radius)
        
        if lid_part is None:
            return s.fail('perception')

        # The lid needs to be aligned with the box axis for the skirt to fit.
        # box.axis is a unit vector [x, y]. We need the angle in radians.
        box_az = math.atan2(box.axis[1], box.axis[0])
        
        # place_on:
        # depth=0.007 for the skirt depth.
        # orient=('axis', box_az) aligns the lid's long axis with the box's axis.
        dest_lid_back = place_on(
            box, 
            lid_part, 
            depth=0.007, 
            orient=('axis', box_az)
        )
        
        held_lid, why = pick_for(r, lid_part, dest_lid_back)
        if held_lid is None:
            return s.fail(why)
        
        # compliant=True allows the skirt to slide into the opening, 
        # reducing the risk of dragging the box across the table.
        why = put(r, held_lid, dest_lid_back, compliant=True)
        if why:
            return s.fail(why)

    return None

