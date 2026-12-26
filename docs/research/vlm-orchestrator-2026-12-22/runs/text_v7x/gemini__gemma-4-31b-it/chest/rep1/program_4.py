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
        
        # The lid's long axis is across the chest. 
        # Since the chest's front faces the base, the unit vector from 
        # the knob (lid.center) to the hinge (at the back) is roughly radial.
        v_back = radial(lid.center)
        
        # The knob is 1 cm from the front edge. Hinge is at the back.
        # Distance from knob to hinge:
        d_knob_to_hinge = lid.length - 0.01
        
        # The hinge is at the top back edge of the chest.
        # Height of hinge is the height of the lid plate (base of the knob).
        z_hinge = lid.knob.base_top
        p_hinge_xy = lid.center + d_knob_to_hinge * v_back
        
        # Initial position of the knob center
        p_knob_shut = np.r_[lid.center, lid.top]
        
    # --- Phase 1: Open the Lid ---
    with step(r, 'open_lid') as s:
        # To avoid the 'unreachable' error from pick_for's complex target check,
        # we define a Place just above the knob to get a simple top-down grasp.
        # The robot can then move the lid in an arc manually.
        place_grasp = place_at(lid.center, z=lid.top + 0.05)
        held_lid, why = pick_for(r, lid, place_grasp, at='top')
        if held_lid is None:
            return s.fail(why)
        
        # Move the lid in an arc to ~100 degrees.
        theta_open = np.radians(100)
        # The knob moves relative to the hinge.
        # Vector from hinge to knob when shut: -d * v_back
        # When open: -d * cos(theta) * v_back (xy) and d * sin(theta) (z)
        # Note: lid is 4mm thick, so the hinge point is at z_hinge.
        p_open_xy = p_hinge_xy - np.cos(theta_open) * d_knob_to_hinge * v_back
        p_open_z = z_hinge + np.sin(theta_open) * d_knob_to_hinge + (lid.top - z_hinge)
        p_open = np.r_[p_open_xy, p_open_z]
        
        # Intermediate point to clear the rim
        p_mid = np.r_[p_hinge_xy - np.cos(np.radians(45)) * d_knob_to_hinge * v_back, 
                      z_hinge + np.sin(np.radians(45)) * d_knob_to_hinge + (lid.top - z_hinge)]

        r.move_line(p_mid, held_lid.R(), T=1.0)
        ok, off = r.move_line(p_open, held_lid.R(), T=1.0)
        
        let_go(r, held_lid)
        s.note(lid_opened=True)

    # --- Phase 2: Place the Cube ---
    with step(r, 'place_cube') as s:
        # Refresh scene
        sc = see(r)
        cube = sc.find('block')
        if cube is None:
            return s.fail('perception')
        
        # The chest's interior center is roughly halfway between front and back.
        # Front is at lid.center - 0.01*v_back. 
        # Chest depth is approx 6cm. Center is approx 3cm from front.
        chest_center_xy = lid.center + (0.03 - 0.01) * v_back
        dest = place_at(chest_center_xy, z=0.004)
        
        held_cube, why = pick_for(r, cube, dest)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest)
        if why:
            return s.fail(why)

    # --- Phase 3: Close the Lid ---
    with step(r, 'close_lid') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception')
        
        # Grasp the knob at its current open position.
        place_close_grasp = place_at(p_open_xy, z=p_open_z + 0.05)
        held_lid, why = pick_for(r, lid, place_close_grasp, at='top')
        if held_lid is None:
            return s.fail(why)
        
        # Move back in an arc to the shut position.
        r.move_line(p_mid, held_lid.R(), T=1.0)
        ok, off = r.move_line(p_knob_shut, held_lid.R(), T=1.0)
        
        let_go(r, held_lid)
        
    return None
