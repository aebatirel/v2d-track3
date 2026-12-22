from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Insert Board B into Board A to form a cross.
    Board A is fixed in a fixture, its slot opens at the top edge (visible).
    Board B is in a holder, its slot opens at the bottom edge (hidden).
    Goal: Pick Board B and insert it vertically into Board A's slot.
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            # If for some reason boards aren't identified as 'board', check 'block'.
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
        
        if board_a is None or board_b is None:
            # Fallback: if both or neither have 'slot', use distance/azimuth.
            # A is typically near az 0, B is offset.
            def get_az(p):
                return math.atan2(p.center[1], p.center[0])
            sorted_by_az = sorted(boards, key=lambda b: abs(get_az(b)))
            board_a = sorted_by_az[0]
            board_b = sorted_by_az[1]

        s.note(board_a_center=board_a.center, board_b_center=board_b.center)

    # Phase 2: Planning
    with step(r, 'planning') as s:
        # Board A's orientation (unit vector along its length).
        # We need Board B to be perpendicular to Board A's axis.
        if hasattr(board_a, 'axis'):
            axis_a = board_a.axis
            az_a = math.atan2(axis_a[1], axis_a[0])
        else:
            # Fallback if axis is not found
            az_a = math.atan2(board_a.center[1], board_a.center[0])
            
        az_b_goal = az_a + math.pi / 2
        
        # Board B is inserted vertically into A's slot.
        # Reference point (underside center) goes to z=0.0.
        z_goal = 0.0
        
        # Hover height must clear Board A's top edge (H is 38-45mm).
        # We use a safe clearance above the height of board A.
        top_a = board_a.top
        hover_height = top_a + 0.04
        
        # Target is the center of Board A, where the slot is.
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
        # Board B is in a holder with 8mm walls.
        # Grasping at 'mid' (approx 20mm) or 'top' clears the walls.
        # 'at=mid' is often more stable for thin parts than 'top'.
        # track_max=None prevents failure if the part hangs or is slightly off.
        held, why = pick_for(r, board_b, dest, at='mid', track_max=None)
        if held is None:
            # If 'mid' fails, retry with 'top'
            held, why = pick_for(r, board_b, dest, at='top', track_max=None)
            if held is None:
                return s.fail(why)

    # Phase 4: Putting Board B into Board A
    with step(r, 'put') as s:
        # Insertion: Board B is lowered vertically into the slot of Board A.
        # compliant=True allows the board to align itself via the 45° lead-in.
        # relax=True ensures the robot stops pushing once the board is seated.
        why = put(
            r, held, dest, 
            wait=0.4, 
            relax=True, 
            compliant=True
        )
        if why:
            return s.fail(why)

    # Final verification
    with step(r, 'verify') as s:
        # Look again to see if the cross is assembled.
        res = check_in(r, 'board', dest)
        s.note(ok=res['ok'], offset=res.get('offset_mm'))

    return None
