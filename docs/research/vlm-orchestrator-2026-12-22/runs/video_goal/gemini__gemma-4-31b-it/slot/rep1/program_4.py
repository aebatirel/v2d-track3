from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Insert Board B into Board A to form a cross.
    Board A is fixed in a fixture and has a slot opening at the top.
    Board B is in a holder and has a slot opening at the bottom.
    The goal is to pick Board B and slide it down into the slot of Board A.
    The final state is a cross where the two boards interlock.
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

    # Phase 2: Planning the insertion
    with step(r, 'planning') as s:
        # Access board geometry. Assuming 'board' is an object with attributes as per API.
        try:
            axis_a = board_a.board.axis
            top_a = board_a.top
        except AttributeError:
            # Fallback if it's a dictionary
            axis_a = board_a.board['axis']
            top_a = board_a.top

        # Long axis of Board A
        az_a = math.atan2(axis_a[1], axis_a[0])
        
        # The boards interlock to form a cross, so Board B must be perpendicular to Board A.
        az_b_goal = az_a + math.pi / 2
        
        # Insertion depth: both boards have half-height slots (H/2).
        # Board A's slot opens at the top, so its bottom is at H/2.
        # Board B's bottom (reference point) should descend to that height.
        z_goal = top_a / 2
        
        # Hover height must be above Board A's top edge to avoid collisions during approach.
        hover_height = top_a + 0.05
        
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
        # Grasping at the 'top' ensures we clear the holder walls when lifting.
        held, why = pick_for(r, board_b, dest, at='top')
        if held is None:
            return s.fail(why)

    # Phase 4: Putting Board B into Board A
    with step(r, 'put') as s:
        # Slot insertion requires high precision.
        # compliant=True allows the part to center itself via the lead-in.
        # relax=True stops the robot from pushing too hard once it hits the bottom.
        # A slow descent speed increases reliability.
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
        # Check if a board is now located at the destination.
        res = check_in(r, 'board', dest)
        if not res['ok']:
            s.note(offset=res.get('offset_mm'))
        else:
            s.note(ok=True)

    return None
