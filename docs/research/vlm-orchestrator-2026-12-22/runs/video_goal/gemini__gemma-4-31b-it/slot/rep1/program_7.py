from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Insert Board B into Board A to form a cross.
    Board A is fixed in a fixture and has a slot opening at the top.
    Board B is in a holder and has a slot opening at the bottom.
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')

        # According to task description and library logs:
        # Board A's slot opens at the top, so it is detected as having a 'slot'.
        # Board B's slot opens at the bottom, so it is not detected by 'see' (which looks at the top).
        board_a = None
        board_b = None
        
        for b in boards:
            if b.slot is not None:
                board_a = b
            else:
                board_b = b
        
        # Fallback: if the slot detection is unreliable, use the fixture constraints.
        # A is at az -30 to +5 deg, B is 0.55-0.8 rad away.
        if board_a is None or board_b is None:
            sorted_boards = sorted(boards, key=lambda b: abs(math.atan2(b.center[1], b.center[0])))
            board_a = sorted_boards[0]
            board_b = sorted_boards[1]
        
        s.note(board_a_center=board_a.center, board_b_center=board_b.center)

    # Phase 2: Planning
    with step(r, 'planning') as s:
        # Board A's axis is the primary axis of the part.
        axis_a = board_a.axis
        top_a = board_a.top
        
        # Long axis azimuth of Board A
        az_a = math.atan2(axis_a[1], axis_a[0])
        
        # Board B must be perpendicular to Board A to form a cross.
        az_b_goal = az_a + math.pi / 2
        
        # The reference point of Board B is its underside.
        # Board A's slot is half-height deep. 
        # To form a cross, B's underside (bottom of its slot) descends to the bottom of A's slot.
        z_goal = top_a / 2.0
        
        # Hover height must clear the top of Board A.
        hover_height = top_a + 0.05
        
        # Create the final destination for Board B.
        # We use the 'axis' feature to align B perpendicularly to A.
        dest = place_at(
            xy=board_a.center,
            z=z_goal,
            hover=hover_height,
            orient=('axis', az_b_goal),
            descent_speed=0.01  # Slow descent for tight slot insertion
        )
        s.note(target_az=az_b_goal, z_goal=z_goal, hover=hover_height)

    # Phase 3: Picking Board B
    with step(r, 'pick') as s:
        # Board B is in a holder with 8mm walls.
        # We MUST use the final destination 'dest' in pick_for so the library
        # finds a grasp that is reachable at the insertion point, avoiding IK issues.
        # Grasping at 'top' ensures we clear the holder walls during the lift.
        held, why = pick_for(r, board_b, dest, at='top')
        if held is None:
            # If 'top' fails, try 'auto' (mid-height), which is still likely above 8mm.
            held, why = pick_for(r, board_b, dest, at='auto')
            if held is None:
                return s.fail(why)

    # Phase 4: Putting Board B into Board A
    with step(r, 'put') as s:
        # Insertion into a tight slot requires compliance and a slow descent.
        # compliant=True allows the board to slide into the 45° lead-in.
        # relax=True prevents pushing too hard once the part is seated.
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
        # Check if Board B is now at the destination.
        res = check_in(r, 'board', dest)
        if not res['ok']:
            s.note(offset=res.get('offset_mm'))
        else:
            s.note(ok=True)

    return None
