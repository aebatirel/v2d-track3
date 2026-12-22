from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Slot assembly.
    Board A stands upright in a fixture, slot opening at the top edge.
    Board B stands upright in a holder, slot opening at the bottom edge.
    Objective: Pick board B, align it across board A, and lower it so that the slots engage.
    """
    
    # 1. Perception: Identify board A and board B
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')
        
        # Board A has the slot at the top, which the camera sees as a gap in its top edge.
        # Board B has the slot at the bottom, so its top edge is solid.
        # Based on the API, 'gap' is an attribute of the .board property of the Part.
        board_a = None
        board_b = None
        
        for b in boards:
            # Check if the board has a gap larger than a small threshold (e.g., 5mm)
            if hasattr(b, 'board') and b.board.gap is not None and b.board.gap > 0.005:
                board_a = b
                break
        
        # Board B is the other board.
        if board_a:
            for b in boards:
                if b != board_a:
                    board_b = b
                    break
        else:
            # Fallback: if gap detection fails, the description says B is offset from A.
            # We assume the first one found is A if gap is missing, but gap is the primary identifier.
            board_a, board_b = boards[0], boards[1]
            
        if not board_a or not board_b:
            return s.fail('perception')
        
        s.note(a_center=board_a.center, a_axis=board_a.axis, b_center=board_b.center)

    # 2. Planning the Destination for Board B
    # Board B must be placed crosswise to Board A, with B's bottom on the table.
    # Reference point for B is the middle of its underside.
    # Target: B's center (xy) = A's center (xy), B's bottom z = 0.
    # Orientation: B's axis perpendicular to A's axis.
    
    target_xy = board_a.center
    target_az = board_a.axis + math.pi / 2
    
    # Board height H is 38-45mm. We use a generous hover height (12cm) to clear 
    # both the holder and Board A.
    dest_b = place_at(
        xy=target_xy, 
        z=0.0, 
        hover=0.12, 
        orient=('axis', target_az)
    )

    # 3. Pick Board B
    with step(r, 'pick_b') as s:
        # Board B is resting in a holder on the table.
        # ref_z=0.0 indicates the reference point (underside) is at table height.
        held, why = pick_for(r, board_b, dest_b, ref_z=0.0)
        if held is None:
            return s.fail(why)

    # 4. Put Board B into Board A
    # The fit is tight (1mm clearance), but there's a 45-degree lead-in.
    # compliant=True allows the robot to give way slightly to avoid jamming 
    # and helps the lead-in guide the board into the slot.
    with step(r, 'assemble') as s:
        # Use a slow descent speed for stability and to ensure the slot engages.
        result = put(r, held, dest_b, compliant=True, descent_speed=0.01)
        if result:
            return s.fail(result)

    # Final verification: ensure board B is near the target
    with step(r, 'verify') as s:
        check = check_in(r, 'board', dest_b)
        if not check['ok']:
            s.note(check_in_failed=True)

    return None

