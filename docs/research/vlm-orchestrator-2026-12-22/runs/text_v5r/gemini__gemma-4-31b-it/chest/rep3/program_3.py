from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    1. Open the hinged lid by its knob.
    2. Place the cube inside the chest.
    3. Close the lid.
    """

    # 1. Initial Perception
    with step(r, 'perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
        
        # p0 is the initial position of the knob center
        p0 = np.r_[lid.knob.center, lid.knob.top]
        # The chest front faces the arm; the hinge is at the back (further from base).
        u = radial(p0[:2])
        s.note(p0=p0, u=u)

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # Calculate the open position: move the knob up and away from the robot.
        # Chest depth is ~6cm, knob is ~1cm from front; distance to hinge ~5cm.
        # Opening the lid ~90 degrees moves the knob roughly 5-7cm up and 5cm back.
        p_open = p0 + 0.06 * np.r_[u, 0] + np.array([0, 0, 0.07])
        dest_open = place_at(p_open[:2], z=p_open[2])
        
        # Plan a grasp that ensures the open position is reachable.
        held_lid, why = pick_for(r, lid, dest_open)
        if held_lid is None:
            return s.fail(why)
        
        # Move the lid to the open position and release.
        why = put(r, held_lid, dest_open)
        if why:
            return s.fail(why)
        s.note(p_open=p_open)

    # 3. Put the cube into the chest
    with step(r, 'place_cube') as s:
        # Look again: the open chest should now be seen as a 'tray'.
        sc = see(r)
        tray = sc.find('tray')
        cube_now = sc.find('block')
        
        if tray is None or cube_now is None:
            return s.fail('perception')
        
        # Use the task description: walls and floor are 4mm thick.
        dest_cube = place_in(tray, cube_now, floor=0.004)
        
        held_cube, why = pick_for(r, cube_now, dest_cube)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest_cube)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        sc = see(r)
        lid_now = sc.find('lid')
        if lid_now is None:
            return s.fail('perception')
        
        # To avoid 'unreachable' failures from pick_for when moving back to 
        # the start position (which is close to the base), we use the v2 pick primitive.
        held_lid, why = pick(r, lid_now)
        if held_lid is None:
            return s.fail(why)
        
        # Move the knob back to the shut position p0.
        r.move_line(p0, held_lid.plan.R, T=2.0)
        let_go(r, held_lid)

    return None
