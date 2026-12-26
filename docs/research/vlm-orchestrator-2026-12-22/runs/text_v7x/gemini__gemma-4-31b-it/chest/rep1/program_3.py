from lib7x import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest.
    1. Open the hinged lid of the chest by its knob.
    2. Place the cube into the chest.
    3. Close the lid.
    """
    
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        if lid is None or cube is None:
            return s.fail('perception')
        
        # Store initial positions
        p_knob_shut = lid.center # Part.center for a lid is the knob center (xy)
        v_back = radial(p_knob_shut)
        R = lid.length - 0.01 # Knob is 1cm from the front edge, hinge is at the back
        
        # Calculate open position for the knob
        # Hinge is at the back edge
        p_hinge_xy = p_knob_shut + R * v_back
        theta_open = np.radians(100) # Open to 100 degrees
        p_open_xy = p_hinge_xy - np.cos(theta_open) * R * v_back
        p_open_z = R * np.sin(theta_open) + 0.02 # Add small offset for safety
        p_open = np.r_[p_open_xy, p_open_z]
        
    # --- Phase 1: Open the Lid ---
    with step(r, 'open_lid') as s:
        # We want to grip the knob and move it to p_open.
        # We use a dummy Place at p_open to help pick_for choose a reachability-safe grasp.
        place_open = place_at(p_open_xy, z=p_open_z)
        held_lid, why = pick_for(r, lid, place_open, at='top')
        if held_lid is None:
            return s.fail(why)
        
        # Lift slightly before swinging to avoid friction with the rim
        r.lift(0.02)
        
        # Move the knob (TCP) to the open position
        # We use move_line for simple control over the TCP
        ok, off = r.move_line(p_open, held_lid.R(), T=2.0)
        
        # Let go of the knob
        let_go(r, held_lid)
        s.note(lid_opened=True)

    # --- Phase 2: Place the Cube ---
    with step(r, 'place_cube') as s:
        # Look again to get current positions
        sc = see(r)
        cube = sc.find('block')
        lid = sc.find('lid') # Still need the lid to find the chest center
        if cube is None or lid is None:
            return s.fail('perception')
        
        # The chest's internal center is roughly the same as the knob's original xy.
        # The floor is 4mm thick.
        dest = place_at(p_knob_shut, z=0.004)
        
        held_cube, why = pick_for(r, cube, dest)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest)
        if why:
            return s.fail(why)

    # --- Phase 3: Close the Lid ---
    with step(r, 'close_lid') as s:
        # Find the open lid
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Target is the original knob position
        p_shut = np.r_[p_knob_shut, lid.knob.top]
        
        # Use a dummy place at the shut position to guide the grasp
        place_shut = place_at(p_knob_shut, z=lid.knob.top)
        held_lid, why = pick_for(r, lid, place_shut, at='top')
        if held_lid is None:
            return s.fail(why)
        
        # Lift slightly to clear the cube/rim if needed
        r.lift(0.01)
        
        # Move knob back to the shut position
        ok, off = r.move_line(p_shut, held_lid.R(), T=2.0)
        
        # Release
        let_go(r, held_lid)
        
    return None
