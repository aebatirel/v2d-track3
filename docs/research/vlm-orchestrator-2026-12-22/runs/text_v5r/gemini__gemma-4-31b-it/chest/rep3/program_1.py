from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    The chest has a hinged lid with a knob.
    """
    
    # 1. Perception: Find the cube and the chest (identified by the lid's knob)
    with step(r, 'initial_perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
        
        # Record initial knob position to know where 'shut' is
        # p0 = [x, y, z] of the knob
        p0 = np.r_[lid.knob.center, lid.knob.top]
        s.note(p0=p0)

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # Calculate a target position for the knob when the lid is open.
        # The chest front faces the arm base, so 'back' (hinge side) is radial.
        # Move the knob up and back.
        p_open = p0 + 0.06 * radial(p0[:2]) + np.array([0, 0, 0.10])
        
        # Use a simple Place to plan the grasp for the knob.
        # We don't need the robot to put it anywhere; we just need the grasp.
        place_knob = place_at(p0, z=p0[2])
        held_lid, why = pick_for(r, lid, place_knob)
        if held_lid is None:
            return s.fail(why)
        
        # Move the knob to the open position.
        # Use the orientation planned by pick_for.
        r.move_line(p_open, held_lid.plan.R, T=2.0)
        let_go(r, held_lid)

    # 3. Put the cube into the chest
    with step(r, 'place_cube') as s:
        # Look again to find the chest interior (now a 'tray') and the cube.
        sc = see(r)
        tray = sc.find('tray')
        # Find the cube again (it might have moved or been re-identified).
        # Use the one nearest to the original cube position.
        cube = sc.find('block', near=cube.center, within=0.10)
        
        if tray is None or cube is None:
            # Fallback: if tray not found, the chest might be seen as a block.
            # But place_in requires a tray or cup.
            return s.fail('perception')
        
        # Define the place inside the chest.
        # Task description says walls/floor are 4mm thick.
        dest = place_in(tray, cube, floor=0.004)
        
        held_cube, why = pick_for(r, cube, dest)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        # Look again to find the lid knob in its current (open) position.
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        p_now = np.r_[lid.knob.center, lid.knob.top]
        
        # Plan grasp for the knob at its current position.
        place_now = place_at(p_now, z=p_now[2])
        held_lid, why = pick_for(r, lid, place_now)
        if held_lid is None:
            return s.fail(why)
        
        # Move the knob back to the initial 'shut' position.
        r.move_line(p0, held_lid.plan.R, T=2.0)
        let_go(r, held_lid)

    return None

