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

        # Distinguish Board A (fixed, slot at top) from Board B (movable, slot at bottom).
        # Board A is located at az -30 to +5 deg.
        # Board B is 0.55-0.8 rad away from A.
        
        board_a = None
        board_b = None
        
        # Try identifying by the 'slot' attribute within the 'board' extra fields.
        # The API says extra fields for board are inside a 'board' attribute.
        for b in boards:
            try:
                if hasattr(b, 'board') and b.board.slot is not None:
                    board_a = b
            except AttributeError:
                pass
        
        # If slot detection didn't work or only one was found, use the fixture positions.
        if board_a is None or len(boards) > 1:
            # Sort by proximity to the 0-azimuth axis (where A is located).
            # board_a is near 0 deg, board_b is 0.55-0.8 rad away.
            sorted_boards = sorted(boards, key=lambda b: abs(math.atan2(b.center[1], b.center[0])))
            # Ensure we don't overwrite the one we found via slot if we only found one.
            if board_a is None:
                board_a = sorted_boards[0]
                board_b = sorted_boards[1]
            else:
                # Find the one that is not board_a.
                board_b = sorted_boards[1] if sorted_boards[0] == board_a else sorted_boards[0]
        
        if board_a is None or board_b is None:
            return s.fail('perception')
        
        s.note(board_a_center=board_a.center, board_b_center=board_b.center)

    # Phase 2: Planning
    with step(r, 'planning') as s:
        # Board A's orientation (axis is a unit vector in xy).
        axis_a = board_a.axis
        az_a = math.atan2(axis_a[1], axis_a[0])
        
        # Board B must be perpendicular to Board A to form a cross.
        az_b_goal = az_a + math.pi / 2
        
        # Board A slot: top to H/2. Board B slot: bottom to H/2.
        # To interlock, B's underside (reference point) should go to the table (z=0).
        z_goal = 0.0
        
        # Hover height must clear the top of Board A.
        # Board A's top is board_a.top.
        hover_height = board_a.top + 0.05
        
        # Create the destination for Board B.
        # Orient is ('axis', az) to align B's long axis.
        dest = place_at(
            xy=board_a.center,
            z=z_goal,
            hover=hover_height,
            orient=('axis', az_b_goal),
            descent_speed=0.01  # Slow descent for precision insertion
        )
        s.note(target_az=az_b_goal, z_goal=z_goal, hover=hover_height)

    # Phase 3: Picking Board B
    with step(r, 'pick') as s:
        # Board B is in a holder with 8mm walls; must pick from the top to clear them.
        # We pass 'dest' to pick_for so the library finds a grasp that works at the goal pose.
        held, why = pick_for(r, board_b, dest, at='top')
        if held is None:
            # Fallback to auto/mid if 'top' fails.
            held, why = pick_for(r, board_b, dest, at='auto')
            if held is None:
                return s.fail(why)

    # Phase 4: Putting Board B into Board A
    with step(r, 'put') as s:
        # Compliance helps the board slide into the 45-degree lead-in of the slot.
        # relax=True avoids pushing too hard once it's seated on the table.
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
        res = check_in(r, 'board', dest)
        if not res['ok']:
            s.note(offset=res.get('offset_mm'))
        else:
            s.note(ok=True)

    return None
