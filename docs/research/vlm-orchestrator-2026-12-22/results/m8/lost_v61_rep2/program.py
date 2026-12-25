from lib61 import *
import numpy as np

def get_lid(sc, exclude=()):
    """Identify the lid. Primarily 'lid', fallback to blocks of appropriate size."""
    lid = sc.find('lid', exclude=exclude)
    if lid:
        return lid
    blocks = sc.all('block')
    blocks = [b for b in blocks if b not in exclude]
    # Lid is typically 7.8-8.8 cm across
    for b in sorted(blocks, key=lambda x: x.length, reverse=True):
        if 0.07 < b.length < 0.10:
            return b
    return None

def get_toy(sc, exclude=()):
    """Identify the toy cube. The smallest block, typically 2.2-2.7 cm."""
    blocks = sc.all('block')
    blocks = [b for b in blocks if b not in exclude]
    if not blocks:
        return None
    # Toy cube is 2.2-2.7 cm
    sorted_blocks = sorted(blocks, key=lambda x: x.length)
    for b in sorted_blocks:
        if 0.015 < b.length < 0.035:
            return b
    return sorted_blocks[0] if sorted_blocks else None

def get_box(sc, lid=None, toy=None, exclude=()):
    """Identify the box. It's the larger object (tray, cup, or block) that isn't the lid or toy."""
    # If lid is provided and it's on something, that's the box
    if lid:
        scene_lid = sc.get(lid)
        if scene_lid and scene_lid.on:
            return scene_lid.on
            
    # The box is typically a tray or a block/cup around 8cm
    # We look for the largest object that isn't the lid or the toy
    candidates = sc.all('tray') + sc.all('cup') + sc.all('block')
    candidates = [c for c in candidates if c not in exclude and c != lid and c != toy]
    
    if not candidates:
        return None
    
    # Return the largest candidate as the box
    return max(candidates, key=lambda x: x.length if hasattr(x, 'length') else 0.1)

def run(r, sk, **options):
    """
    Task: Put the toy block away in the toy box.
    1. Remove the lid by its knob and place it aside.
    2. Put the toy block into the box.
    3. Replace the lid, ensuring it's aligned and the box doesn't move.
    """
    
    # --- Phase 1: Remove Lid ---
    with step(r, 'remove_lid') as s:
        sc = see(r)
        lid = get_lid(sc)
        if lid is None:
            return s.fail('perception')
        
        # Use the lid to find the box initially
        box = get_box(sc, lid=lid)
        
        # Find a reachable spot for the lid. Try multiple distances to avoid 'unreachable'.
        place_lid_aside = None
        for dist in [0.10, 0.08, 0.12]:
            place_lid_aside = place_aside(r, lid, dist=dist, scene=sc, clear_r=0.02)
            if place_lid_aside:
                break
        
        if place_lid_aside is None:
            return s.fail('unreachable')
            
        held_lid, why = pick_for(r, lid, place_lid_aside)
        if held_lid is None:
            return s.fail(why)
            
        why = put(r, held_lid, place_lid_aside)
        if why:
            return s.fail(why)

    # --- Phase 2: Place Block in Box ---
    with step(r, 'block_in_box') as s:
        sc = see(r)
        # Recalibrate identities
        lid_now = get_lid(sc)
        toy = get_toy(sc, exclude=[lid_now] if lid_now else [])
        box = get_box(sc, toy=toy, exclude=[lid_now] if lid_now else [])
        
        if box is None or toy is None:
            return s.fail('perception')

        # Determine placement for the block inside the box
        if box.kind in ('tray', 'cup'):
            dest_block = place_in(box, toy, floor=0.004, clear_over=0.02)
        else:
            # Fallback: place it at the center of the box's top
            dest_block = place_at(
                box.center, 
                z=0.004, 
                hover=box.top + 0.03,
                clear=[(box.center, box.radius, box.top)]
            )
        
        # Grasp toy block at mid-height for stability
        held_block, why = pick_for(r, toy, dest_block, at='mid')
        if held_block is None:
            return s.fail(why)
            
        # Use compliant descent to ensure we don't push the box
        why = put(r, held_block, dest_block, compliant=True)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        toy_now = get_toy(sc)
        lid = get_lid(sc, exclude=[toy_now] if toy_now else [])
        box = get_box(sc, toy=toy_now, exclude=[lid] if lid else [])
        
        if lid is None or box is None:
            return s.fail('perception')
        
        # Orientation Goal: align the lid axis with the box axis.
        # box.axis is a vector; turn_to requires an angle (rad).
        box_az = np.arctan2(box.axis[1], box.axis[0])
        orient_goal = ('axis', box_az)
        
        # Lid skirt depth is 7mm.
        place_lid_back = place_on(
            box, 
            lid, 
            depth=0.007, 
            orient=orient_goal,
            clear_over=0.02
        )
        
        held_lid, why = pick_for(r, lid, place_lid_back)
        if held_lid is None:
            return s.fail(why)
            
        # High precision descent to prevent shifting the box
        place_lid_back.descent_speed = 0.01
        why = put(r, held_lid, place_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None
