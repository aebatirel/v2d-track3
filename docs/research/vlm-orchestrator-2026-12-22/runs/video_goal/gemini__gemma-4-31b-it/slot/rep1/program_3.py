from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Insert Board B into Board A.
    Board A is fixed in a fixture and has a slot opening at the top.
    Board B is in a holder and has a slot opening at the bottom.
    The goal is to pick Board B and slide it down into the slot of Board A.
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')

        board_a = None
        board_b = None

        # Distinguish between Board A and Board B.
        # Board A's slot opens at the top edge; Board B's at the bottom.
        # The 'board' attribute of a 'board' part is a dictionary.
        for b in boards:
            # Check the dictionary for gap_at
            gap_at = b.board.get('gap_at')
            if gap_at == 'top':
                board_a = b
            elif gap_at == 'bottom':
                board_b = b
        
        # Fallback: if gap_at isn't available or consistent, use the described azimuths.
        # Board A: azimuth between -30 and +5 degrees.
        # Board B: 0.55-0.8 rad away from A.
        if board_a is None or board_b is None:
            # Sort by absolute azimuth from the x-axis.
            sorted_boards = sorted(boards, key=lambda b: abs(math.atan2(b.center[1], b.center[0])))
            board_a = sorted_boards[0]
            board_b = sorted_boards[1]

        if board_a is None or board_b is None:
            return s.fail('perception')

        s.note(board_a_center=board_a.center, board_b_center=board_b.center)

    # Phase 2: Planning the insertion
    with step(r, 'planning') as s:
        # Board B must be aligned with Board A's long axis.
        # The board axis is a unit vector provided in the board dictionary.
        axis_a = board_a.board['axis']
        az_a = math.atan2(axis_a[1], axis_a[0])
        
        # The reference point for a board is the middle of its underside.
        # We place Board B exactly over Board A's center.
        # Since both have slots in the middle, this aligns the slots.
        # z=0.0 puts Board B's bottom on the table (it's half-inserted in A).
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
        # Board B is in a holder with 8mm walls.
        # Grasping at the 'top' ensures we clear the holder walls during lift.
        held, why = pick_for(r, board_b, dest, at='top')
        if held is None:
            return s.fail(why)

    # Phase 4: Putting Board B into Board A
    with step(r, 'put') as s:
        # Slot insertion requires some flexibility.
        # compliant=True allows the part to center itself via the lead-in.
        # relax=True stops the robot from pushing too hard once seated.
        # la slow descent speed increases reliability.
        why = put(r, held, dest, wait=0.5, relax=True, compliant=True, descent_speed=0.01)
        if why:
            return s.fail(why)

    # Final verification
    with step(r, 'verify') as s:
        # Ensure the part is at the destination.
        res = check_in(r, 'board', dest)
        if not res['ok']:
            s.note(offset=res.get('offset_mm'))
        else:
            s.note(ok=True)

    return None
