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

        # Board A is fixed in a fixture at azimuth between -30 and +5 degrees.
        # Board B is in a holder, 0.55-0.8 rad away from A.
        # We identify Board A as the one closest to azimuth 0 (X-axis).
        sorted_boards = sorted(boards, key=lambda b: abs(math.atan2(b.center[1], b.center[0])))
        board_a = sorted_boards[0]
        board_b = sorted_boards[1]
        
        s.note(board_a_center=board_a.center, board_b_center=board_b.center)

    # Phase 2: Planning
    with step(r, 'planning') as s:
        # Access board geometry.
        # The board long axis 'axis' is used to determine the cross orientation.
        try:
            # API says Part has 'axis' attribute, or board.axis
            axis_a = board_a.axis if hasattr(board_a, 'axis') else board_a.board.axis
            top_a = board_a.top
        except AttributeError:
            # Fallback to dictionary access if needed
            axis_a = board_a.board['axis'] if isinstance(board_a.board, dict) else board_a.board.axis
            top_a = board_a.top

        # Long axis azimuth of Board A
        az_a = math.atan2(axis_a[1], axis_a[0])
        
        # Board B must be perpendicular to Board A to form a cross
        az_b_goal = az_a + math.pi / 2
        
        # The reference point of Board B is its underside.
        # For insertion, the underside of B should descend to the bottom of A's slot (H/2).
        z_goal = top_a / 2.0
        
        # Hover height should be clear of Board A's top edge.
        hover_height = top_a + 0.05
        
        # Create the final destination.
        # Using 'axis' as the feature name for orientation; if this fails, 
        # we may need a v2 carry/lower approach.
        dest = place_at(
            xy=board_a.center,
            z=z_goal,
            hover=hover_height,
            orient=('axis', az_b_goal)
        )
        s.note(target_az=az_b_goal, z_goal=z_goal, hover=hover_height)

    # Phase 3: Picking Board B
    with step(r, 'pick') as s:
        # Board B is in a holder with 8mm walls. 
        # Grasping at 'top' or 'auto' ensures we can lift it straight up.
        # We pass a simplified place to pick_for to avoid potential 'perception' 
        # errors caused by restrictive orientation constraints during the grasp search.
        pick_dest = place_at(board_a.center, z=0.02)
        held, why = pick_for(r, board_b, pick_dest, at='top')
        if held is None:
            # If 'top' fails, try 'auto'
            held, why = pick_for(r, board_b, pick_dest, at='auto')
            if held is None:
                return s.fail(why)

    # Phase 4: Putting Board B into Board A
    with step(r, 'put') as s:
        # Insertion into a tight slot requires compliance and a slow descent.
        # compliant=True allows the board to slide into the lead-in.
        # relax=True prevents pushing too hard once seated.
        # We use the destination defined in the planning phase for correct orientation.
        why = put(
            r, held, dest, 
            wait=0.5, 
            relax=True, 
            compliant=True, 
            descent_speed=0.01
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
