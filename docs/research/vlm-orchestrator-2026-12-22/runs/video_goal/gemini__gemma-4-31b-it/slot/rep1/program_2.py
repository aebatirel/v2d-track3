from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Replicate the action of inserting Board B into Board A.
    Board A: Fixed, slot opens at top edge.
    Board B: Removable, slot opens at bottom edge.
    Goal: Pick Board B and slide it down into the slot of Board A.
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')

        # Identify Board A (fixed) and Board B (removable)
        # Board A is at azimuth -30 to +5 degrees.
        # Board B is 0.55-0.8 rad (approx 31-45 deg) away from A.
        # We distinguish them by proximity to the x-axis (azimuth 0).
        board_a = None
        board_b = None
        
        # Sort boards by the absolute value of their azimuth from the robot base
        # The one closest to azimuth 0 is Board A.
        sorted_boards = sorted(boards, key=lambda b: abs(math.atan2(b.center[1], b.center[0])))
        board_a = sorted_boards[0]
        board_b = sorted_boards[1]
        
        # Additional check: Board A should have a gap detected at the top edge.
        # If Board B also has one (unlikely), the azimuth check is the primary discriminator.
        # Note: Accessing board-specific fields requires .board attribute.
        if hasattr(board_a, 'board') and board_a.board.gap is None:
            # If the closest one doesn't have a gap, maybe the other one does.
            if hasattr(board_b, 'board') and board_b.board.gap is not None:
                board_a, board_b = board_b, board_a

        s.note(board_a_center=board_a.center, board_b_center=board_b.center)

    # Phase 2: Planning the insertion
    with step(r, 'planning') as s:
        # Board B must be aligned with Board A's long axis.
        # board_a.board.axis gives the direction of the board.
        az_a = math.atan2(board_a.board.axis[1], board_a.board.axis[0])
        
        # We use place_at to precisely control the height and hover.
        # Reference point of Board B (underside) should end at z = 0.0.
        # The target xy is the center of Board A.
        # Hover should be well above the top of Board A to avoid collisions.
        hover_height = board_a.top + 0.05
        
        dest = place_at(
            xy=board_a.center,
            z=0.0,
            hover=hover_height,
            orient=('axis', az_a)
        )
        s.note(target_az=az_a, hover=hover_height)

    # Phase 3: Picking Board B
    with step(r, 'pick') as s:
        # Grasp at the top of Board B to ensure we clear the holder walls (8mm high).
        # The 'top' parameter tells pick_for to plan a grasp near the top of the part.
        held, why = pick_for(r, board_b, dest, at='top')
        if held is None:
            return s.fail(why)

    # Phase 4: Putting Board B into Board A
    with step(r, 'put') as s:
        # compliant=True is critical for the slot insertion:
        # it allows the arm to give way slightly sideways, letting the lead-in 
        # guide the board into the slot.
        # relax=True ensures the robot stops pushing once the part is seated.
        # A slow descent speed increases the chance of a successful fit.
        why = put(r, held, dest, wait=0.5, relax=True, compliant=True, descent_speed=0.01)
        if why:
            return s.fail(why)

    # Final verification
    with step(r, 'verify') as s:
        # Verify that a board is located at the destination.
        res = check_in(r, 'board', dest)
        if not res['ok']:
            s.note(offset=res.get('offset_mm'))
        else:
            s.note(ok=True)

    return None

