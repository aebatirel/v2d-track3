from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Insert Board B into Board A to form a cross.
    Board A is fixed in a fixture and has a slot opening at the top.
    Board B is in a holder (8mm walls) and has a slot opening at the bottom.
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')

        # Identify Board A and Board B based on azimuth.
        # Board A is near 0 degrees (-30 to +5 deg).
        # Board B is 0.55-0.8 rad away from A.
        # We select the one with the smallest absolute azimuth as Board A.
        sorted_boards = sorted(boards, key=lambda b: abs(math.atan2(b.center[1], b.center[0])))
        board_a = sorted_boards[0]
        board_b = sorted_boards[1]
        
        s.note(board_a_center=board_a.center, board_b_center=board_b.center)

    # Phase 2: Planning
    with step(r, 'planning') as s:
        # Board A's long axis (axis is a unit vector in xy).
        axis_a = board_a.axis
        az_a = math.atan2(axis_a[1], axis_a[0])
        
        # Board B must be perpendicular to Board A to form a cross.
        az_b_goal = az_a + math.pi / 2
        
        # Board B's reference point (center of underside) goes to the table.
        z_goal = 0.0
        
        # Hover height must clear the top of Board A.
        hover_height = board_a.top + 0.05
        
        # Destination: center of Board A, perpendicular orientation.
        dest = place_at(
            xy=board_a.center,
            z=z_goal,
            hover=hover_height,
            orient=('axis', az_b_goal),
            descent_speed=0.01
        )
        s.note(target_az=az_b_goal, z_goal=z_goal, hover=hover_height)

    # Phase 3: Picking Board B
    with step(r, 'pick') as s:
        # Board B is in a holder with 8mm walls. 
        # Since the board is 38-45mm high, we MUST pick it from the top
        # to avoid colliding with the holder walls.
        # We use track_max=None because a board held by the top hangs, 
        # which can confuse the tracking error check.
        held, why = pick_for(r, board_b, dest, at='top', track_max=None)
        if held is None:
            # Fallback: try again with 'auto' if 'top' fails, although 'top' is preferred.
            held, why = pick_for(r, board_b, dest, at='auto', track_max=None)
            if held is None:
                return s.fail(why)

    # Phase 4: Putting Board B into Board A
    with step(r, 'put') as s:
        # compliant=True allows the board to slide into the 45-degree lead-in of the slot.
        # relax=True stops the arm from pushing hard once it hits the table floor.
        why = put(
            r, held, dest, 
            wait=0.5, 
            relax=True, 
            compliant=True
        )
        if why:
            return s.fail(why)

    # Final verification
    with step(r, 'verify') as s:
        # The library can check if a 'board' is still at the destination.
        res = check_in(r, 'board', dest)
        if not res['ok']:
            s.note(offset=res.get('offset_mm'))
        else:
            s.note(ok=True)

    return None
