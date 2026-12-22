from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Insert Board B into Board A to form a cross.
    Board A is fixed in a fixture, its slot opens at the top edge.
    Board B is in a holder, its slot opens at the bottom edge.
    Goal: Pick Board B from its holder and insert it vertically into Board A's slot.
    
    Based on the video:
    1. Perceive both boards.
    2. Identify Board A (with slot) and Board B (without visible slot).
    3. Plan a vertical insertion of B into A.
    4. Pick B from the top (to clear the 8mm holder walls).
    5. Put B into A using compliance to align via the 45-degree lead-in.
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            # Fallback to 'block' if 'board' detection fails
            all_candidates = boards + sc.all('block')
            if len(all_candidates) < 2:
                return s.fail('perception')
            boards = all_candidates

        # Board A has the slot at the top (visible to the camera).
        # Board B has the slot at the bottom (hidden by the table/holder).
        board_a = None
        board_b = None
        for b in boards:
            # The 'slot' attribute is populated when the library sees the gap.
            if hasattr(b, 'slot') and b.slot is not None:
                board_a = b
            else:
                board_b = b
        
        # Robust fallback if slot detection is inconsistent
        if board_a is None or board_b is None:
            # A is typically the one closer to azimuth 0.
            def get_az(p):
                return math.atan2(p.center[1], p.center[0])
            sorted_by_az = sorted(boards, key=lambda b: abs(get_az(b)))
            board_a = sorted_by_az[0]
            board_b = sorted_by_az[1]

        s.note(board_a_center=board_a.center, board_b_center=board_b.center)

    # Phase 2: Planning
    with step(r, 'planning') as s:
        # Board A's orientation (unit vector along its length).
        # We need Board B's axis to be perpendicular to Board A's axis.
        if hasattr(board_a, 'axis'):
            axis_a = board_a.axis
            az_a = math.atan2(axis_a[1], axis_a[0])
        else:
            # Fallback using center if axis is missing
            az_a = math.atan2(board_a.center[1], board_a.center[0])
            
        az_b_goal = az_a + math.pi / 2
        
        # Board B is inserted vertically into A's slot.
        # The slot is H/2 deep, so the bottom of Board B will be at z = H/2.
        # We set z_goal slightly lower to ensure it is fully seated.
        z_goal = (board_a.top / 2.0) - 0.005
        
        # Hover height must clear Board A's top edge.
        hover_height = board_a.top + 0.05
        
        # Target is the center of Board A, where the slot is located.
        dest = place_at(
            xy=board_a.center,
            z=z_goal,
            hover=hover_height,
            orient=('axis', az_b_goal),
            descent_speed=0.015
        )
        s.note(target_az=az_b_goal, z_goal=z_goal, hover=hover_height)

    # Phase 3: Picking Board B
    with step(r, 'pick') as s:
        # Board B is in a holder with 8mm high walls on both faces.
        # To avoid colliding with the walls, we MUST grasp Board B at the top.
        # track_max=None is used because the thin board may produce high tracking errors.
        held, why = pick_for(r, board_b, dest, at='top', track_max=None)
        if held is None:
            # Final attempt with 'mid' if 'top' fails, though 'top' is preferred.
            held, why = pick_for(r, board_b, dest, at='mid', track_max=None)
            if held is None:
                return s.fail(why)

    # Phase 4: Putting Board B into Board A
    with step(r, 'put') as s:
        # Insertion: Board B is lowered vertically into the slot of Board A.
        # compliant=True allows the board to slide into the slot via the 45° lead-in.
        # relax=True ensures the robot stops pushing once it hits the bottom of the slot.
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
        # Verify that the board is now at the target location.
        res = check_in(r, 'board', dest)
        s.note(ok=res['ok'], offset=res.get('offset_mm'))

    return None

