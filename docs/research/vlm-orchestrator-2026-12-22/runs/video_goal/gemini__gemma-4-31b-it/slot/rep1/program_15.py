from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Insert Board B into Board A to form a cross.
    Board A is fixed in a fixture, its slot opens at the top edge.
    Board B is in a holder, its slot opens at the bottom edge.
    Goal: Pick Board B from its holder and insert it vertically into Board A's slot.

    Plan:
    1. Identify Board A (slot at top) and Board B (slot at bottom).
    2. Calculate the target orientation (Board B perpendicular to Board A).
    3. Pick Board B from the middle of its height to clear the holder walls.
    4. Insert Board B vertically into Board A's slot using compliance and relaxation.
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            # Fallback to 'block' if 'board' detection is incomplete
            all_candidates = boards + sc.all('block')
            if len(all_candidates) < 2:
                return s.fail('perception')
            boards = all_candidates

        # Board A has the slot opening at the top (visible to the camera).
        # Board B has the slot opening at the bottom (hidden).
        board_a = None
        board_b = None
        for b in boards:
            if hasattr(b, 'slot') and b.slot is not None:
                board_a = b
            else:
                board_b = b
        
        # Fallback identification if slot detection fails
        if board_a is None or board_b is None:
            # Board A is specified to be at an azimuth between -30 and +5 degrees.
            # Board B is shifted by 0.55-0.8 rad.
            def get_az(p):
                return math.atan2(p.center[1], p.center[0])
            sorted_by_az = sorted(boards, key=lambda b: abs(get_az(b)))
            board_a = sorted_by_az[0]
            board_b = sorted_by_az[1]

        s.note(board_a_center=board_a.center, board_b_center=board_b.center)

    # Phase 2: Planning
    with step(r, 'planning') as s:
        # Board A's orientation (unit vector along its length).
        if hasattr(board_a, 'axis') and board_a.axis is not None:
            axis_a = board_a.axis
            az_a = math.atan2(axis_a[1], axis_a[0])
        else:
            # Fallback: use center relative to base if axis is missing
            az_a = math.atan2(board_a.center[1], board_a.center[0])
            
        # Board B must be perpendicular to Board A.
        az_b_goal = az_a + math.pi / 2
        
        # Board A's slot is H/2 deep and opens at the top.
        # Board B's reference point is its underside.
        # To seat B into A, B's reference point must reach the bottom of A's slot.
        # Bottom of slot = top - H/2 = H/2.
        z_goal = board_a.top / 2.0
        
        # Hover height must comfortably clear the top of Board A.
        hover_height = board_a.top + 0.05
        
        # The target xy is Board A's center (where the slot is).
        # We use 'axis' as the feature for orientation since it's a board.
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
        # We grasp at 'auto' (mid-height), which is safely above 8mm.
        # track_max=None is essential for thin boards to prevent false 'dropped' or 'perception' labels.
        held, why = pick_for(r, board_b, dest, at='auto', track_max=None)
        if held is None:
            return s.fail(why)

    # Phase 4: Putting Board B into Board A
    with step(r, 'put') as s:
        # Vertical insertion: B's bottom slot into A's top slot.
        # compliant=True: allow sliding into the 45-degree lead-in.
        # relax=True: stop pushing once it reaches the bottom of the slot.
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
        s.note(ok=res['ok'], offset=res.get('offset_mm'))

    return None
