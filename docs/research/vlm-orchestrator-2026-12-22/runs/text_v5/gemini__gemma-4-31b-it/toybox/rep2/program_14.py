from lib5 import *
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

def get_box(sc, lid=None, exclude=()):
    """Identify the box. Primarily 'tray', fallback to 'cup' or large 'block'."""
    # If lid is provided and it is on something, that something is the box
    if lid:
        scene_lid = sc.get(lid)
        if scene_lid and scene_lid.on:
            return scene_lid.on
            
    box = sc.find('tray', exclude=exclude)
    if box:
        return box
    
    # Fallback to cup (sometimes square boxes are seen as cups) or block
    # The box is the largest remaining item that isn't the lid
    candidates = sc.all('block') + sc.all('cup')
    candidates = [c for c in candidates if c not in exclude]
    if not candidates:
        return None
    
    return max(candidates, key=lambda x: x.length if hasattr(x, 'length') else 0.1)

def get_toy(sc, exclude=()):
    """Identify the toy cube. The smallest block."""
    blocks = sc.all('block')
    blocks = [b for b in blocks if b not in exclude]
    if not blocks:
        return None
    # Toy cube is 2.2-2.7 cm
    sorted_blocks = sorted(blocks, key=lambda x: x.length)
    for b in sorted_blocks:
        if 0.01 < b.length < 0.04:
            return b
    return sorted_blocks[0]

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
        
        # Identifying the box early helps keep it tracked
        box = get_box(sc, lid=lid)
        
        # Find a reachable spot for the lid
        place_lid_aside = None
        for dist in [0.12, 0.10, 0.08]:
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
        # Use an exclude list of non-None parts
        exclude_list = [p for p in [get_lid(sc)] if p is not None]
        box = get_box(sc, exclude=exclude_list)
        toy = get_toy(sc, exclude=exclude_list + ([box] if box else []))
        
        if box is None or toy is None:
            return s.fail('perception')

        # Determine placement for the block inside the box
        if box.kind in ('tray', 'cup'):
            dest_block = place_in(box, toy, floor=0.004, clear_over=0.02)
        else:
            # Fallback for 'block' kind boxes
            dest_block = place_at(
                box.center, 
                z=0.004, 
                hover=box.top + 0.03,
                clear=[(box.center, box.radius, box.top)]
            )
        
        # Use 'mid' grasp for the toy block to ensure stability
        held_block, why = pick_for(r, toy, dest_block, at='mid')
        if held_block is None:
            return s.fail(why)
            
        # compliant=True to avoid moving the box
        why = put(r, held_block, dest_block, compliant=True)
        if why:
            return s.fail(why)

    # --- Phase 3: Replace Lid ---
    with step(r, 'replace_lid') as s:
        sc = see(r)
        exclude_list = [p for p in [get_toy(sc)] if p is not None]
        lid = get_lid(sc, exclude=exclude_list)
        box = get_box(sc, exclude=exclude_list + ([lid] if lid else []))
        
        if lid is None or box is None:
            return s.fail('perception')
        
        # Alignment: Use the part's 'axis' which is available for all kinds.
        # For square parts, aligning the axes aligns the plates.
        orient_goal = ('axis', box.axis)
        
        # Lid depth (skirt) is 7mm.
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
            
        # Use compliant descent and low speed to prevent shifting the box.
        place_lid_back.descent_speed = 0.01
        why = put(r, held_lid, place_lid_back, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

