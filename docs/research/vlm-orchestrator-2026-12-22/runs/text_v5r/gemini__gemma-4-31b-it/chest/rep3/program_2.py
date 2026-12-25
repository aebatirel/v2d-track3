from lib5 import *
import numpy as np

def run(r, sk, **options):
    """
    Task: Put the cube into the chest and close the lid.
    The chest has a hinged lid with a knob.
    The lid is hinged at the back, so to open it, we pull the knob 
    up and away from the robot.
    """

    # 1. Initial Perception: Find the cube and the lid
    with step(r, 'initial_perception') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block')
        
        if lid is None or cube is None:
            return s.fail('perception')
        
        # p0 is the initial position of the knob
        p0 = np.r_[lid.knob.center, lid.knob.top]
        s.note(p0=p0)

    # 2. Open the lid
    with step(r, 'open_lid') as s:
        # The chest front faces the arm. The hinge is at the back.
        # The vector from the arm base to the knob's center defines the 'away' direction.
        u = radial(p0[:2])
        u_3d = np.r_[u, 0]
        
        # Calculate the open position: move the knob slightly away and up.
        # Distance from knob to hinge is approx 5 cm.
        # Opening angle is approx 90 degrees.
        p_open = p0 + 0.05 * u_3d + np.array([0, 0, 0.07])
        s.note(p_open=p_open)
        
        # To grasp the knob, we plan a grasp for the lid as if it were placed at p0.
        # pick_for requires a Place; place_at is the most generic.
        place_knob_start = place_at(p0[:2], z=p0[2])
        held_lid, why = pick_for(r, lid, place_knob_start)
        if held_lid is None:
            return s.fail(why)
        
        # Move the knob in an arc-like motion to the open position.
        # r.move_line is a straight path; for a small chest, this is often sufficient
        # if the path is clear, as the knob is a smooth ball.
        r.move_line(p_open, held_lid.plan.R, T=2.0)
        let_go(r, held_lid)

    # 3. Put the cube into the chest
    with step(r, 'place_cube') as s:
        # Look again: once the lid is open, the interior is seen as a 'tray'.
        sc = see(r)
        tray = sc.find('tray')
        # Find the cube again (ensure identity).
        cube_now = sc.find('block', near=cube.center, within=0.15)
        
        if tray is None or cube_now is None:
            # If tray not seen, fallback to the location where the chest was.
            # The chest's approximate center is near p0.
            # We create a dummy tray or use place_at.
            return s.fail('perception')
        
        # The chest has a 4mm thick floor.
        dest = place_in(tray, cube_now, floor=0.004)
        
        held_cube, why = pick_for(r, cube_now, dest)
        if held_cube is None:
            return s.fail(why)
        
        why = put(r, held_cube, dest)
        if why:
            return s.fail(why)

    # 4. Close the lid
    with step(r, 'close_lid') as s:
        # Look again to find the lid's current position.
        sc = see(r)
        lid_now = sc.find('lid')
        if lid_now is None:
            return s.fail('perception')
        
        p_now = np.r_[lid_now.knob.center, lid_now.knob.top]
        
        # Plan a grasp for the knob at its current open position.
        place_knob_now = place_at(p_now[:2], z=p_now[2])
        held_lid, why = pick_for(r, lid_now, place_knob_now)
        if held_lid is None:
            return s.fail(why)
        
        # Move the knob back to the original shut position p0.
        r.move_line(p0, held_lid.plan.R, T=2.0)
        let_go(r, held_lid)

    return None
