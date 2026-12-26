from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the hinged lid of the chest by its knob.
    2. Place the cube into the chest.
    3. Close the lid.
    """
    
    # --- Phase 1: Perception and Opening the Lid ---
    with step(r, 'open_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube_start = sc.find('block')
        
        if lid is None:
            return s.fail('perception')
        if cube_start is None:
            # The cube might be hidden or missed, but we need the lid first
            s.note(cube_not_seen=True)
            
        # The lid is shut. The knob is the grip point.
        # Identify the direction to the hinge (away from base).
        p_knob = lid.knob.center
        v_back = radial(p_knob)
        
        # Target open position: knob swings up and back.
        # Dist from knob to hinge is approx length - 0.01m.
        # For theta ~ 80 deg: z = R*sin(theta), x_off = R*(1-cos(theta))
        R = lid.length - 0.01
        theta = np.radians(80)
        p_open_xy = p_knob + R * (1 - np.cos(theta)) * v_back
        p_open_z = R * np.sin(theta)
        p_open = np.r_[p_open_xy, p_open_z]
        
        # We use a dummy place at the open position to guide pick_for's grasp selection.
        # The reference point of a lid is the middle of the plate's underside.
        # p_open is the knob's position; the plate's center is lower.
        place_open = place_at(p_open_xy, z=p_open_z - 0.02)
        
        held, why = pick_for(r, lid, place_open)
        if held is None:
            return s.fail(why)
            
        # Execute the swing. move_line to p_open (knob target).
        # Since the arm is now holding the lid, we steer the knob.
        # held.plan.info['target'] is the body's reference point.
        # We want the knob to reach p_open.
        # Let's use r.move_line with the current orientation.
        ok, off = r.move_line(p_open, held.R(), T=2.0)
        
        # Release the lid.
        let_go(r, held)
        s.note(lid_opened=True)

    # --- Phase 2: Place the Cube ---
    with step(r, 'place_cube') as s:
        # Look again to find the open chest (tray) and the cube.
        sc = see(r)
        chest = sc.find('tray')
        if chest is None:
            # If not a tray, maybe it's still a block (though unlikely if open)
            chest = sc.find('block', exclude=[]) # This is risky; we need to distinguish cube.
            # Let's try to find the largest block as the chest.
            blocks = sc.all(kind='block')
            if len(blocks) >= 2:
                blocks.sort(key=lambda p: p.length * p.width, reverse=True)
                chest = blocks[0]
            elif len(blocks) == 0:
                return s.fail('perception')

        cube = sc.find('block', exclude=[chest] if chest else [])
        if cube is None:
            return s.fail('perception')
            
        # Place the cube inside.
        # Task description: floor is 4mm thick.
        dest = place_in(chest, cube, floor=0.004)
        
        held, why = pick_for(r, cube, dest)
        if held is None:
            return s.fail(why)
            
        why = put(r, held, dest)
        if why:
            return s.fail(why)

    # --- Phase 3: Close the Lid ---
    with step(r, 'close_lid') as s:
        # Find the lid in its open position.
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
            
        # Shut position is the original perceived knob center.
        # If we didn't save it, we can estimate from the chest's center.
        # But we have p_knob from Phase 1.
        p_shut = p_knob 
        
        # Pick the lid at its current open position.
        # Use a dummy place at the shut position.
        place_shut = place_at(p_shut, z=0.0)
        held, why = pick_for(r, lid, place_shut)
        if held is None:
            return s.fail(why)
            
        # Move the knob back to the shut position.
        ok, off = r.move_line(p_shut, held.R(), T=2.0)
        
        # Release.
        let_go(r, held)
        
    return None
