from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Insert Board B into Board A to form a cross.
    Board A: Fixed in a fixture, slot opens at the top (visible to camera).
    Board B: In a holder (8mm walls), slot opens at the bottom (not visible).
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')

        # Board A's slot opens at the top edge, so it's detected as having a slot.
        # Board B's slot opens at the bottom edge, so it's not detected by the top camera.
        board_a = next((b for b in boards if b.slot is not None), None)
        board_b = next((b for b in boards if b.slot is None), None)

        # Fallback if perception doesn't perfectly distinguish slots
        if board_a is None or board_b is None:
            # Based on the task, A is near 0 deg, B is 0.55-0.8 rad away.
            sorted_boards = sorted(boards, key=lambda b: abs(math.atan2(b.center[1], b.center[0])))
            board_a = sorted_boards[0]
            board_b = sorted_boards[1]
        
        s.note(board_a_center=board_a.center, board_b_center=board_b.center)

    # Phase 2: Planning
    with step(r, 'planning') as s:
        # Board A's long axis (unit vector).
        axis_a = board_a.axis
        az_a = math.atan2(axis_a[1], axis_a[0])
        
        # Board B must be perpendicular to Board A to form a cross.
        az_b_goal = az_a + math.pi / 2
        
        # The boards are flat on the table in the end.
        z_goal = 0.0
        
        # Hover height must be high enough to clear the top of Board A (which is fixed).
        hover_height = board_a.top + 0.05
        
        # Destination: centered on Board A's slot.
        # We use ('axis', az_b_goal) assuming 'axis' is the feature the library uses 
        # for boards to align their length.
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
        # A 'top' grasp is necessary to lift it straight up without hitting walls.
        # track_max=None is used because the board hangs by its top edge.
        held, why = pick_for(r, board_b, dest, at='top', track_max=None)
        if held is None:
            # If 'top' fails, try 'auto' as a last resort.
            held, why = pick_for(r, board_b, dest, at='auto', track_max=None)
            if held is None:
                return s.fail(why)

    # Phase 4: Putting Board B into Board A
    with step(r, 'put') as s:
        # compliant=True allows the board to slide into the lead-in of the slot.
        # relax=True stops the arm from pushing hard once it is seated.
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
