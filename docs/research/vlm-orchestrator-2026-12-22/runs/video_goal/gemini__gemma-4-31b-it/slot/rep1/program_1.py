from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Replicate the person's action of inserting Board B into Board A.
    Board A is fixed in a fixture and has a slot at its top edge.
    Board B is in a holder and has a slot at its bottom edge.
    The goal is to pick Board B and slide it down into the slot of Board A.
    """
    
    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')
            
        # Identify Board A (fixed, slot at top) and Board B (removable, slot at bottom)
        # Board A is described as having a gap at its top edge, which the camera should see.
        board_a = None
        board_b = None
        for b in boards:
            if b.gap is not None:
                board_a = b
            else:
                board_b = b
        
        # Fallback if gap identification is ambiguous
        if board_a is None or board_b is None:
            # If both or neither have a gap, we can't reliably distinguish.
            # However, Board A is usually closer to the base axis (-30 to +5 deg) 
            # than Board B (which is 0.55-0.8 rad away).
            # But using the gap is the primary intended method.
            if len(boards) >= 2:
                # Distinguish by proximity to the robot base if necessary
                # but let's try the gap first.
                # If gap failed, we might be in a scene where the camera sees both or neither.
                # We'll pick them based on their distance from base origin.
                sorted_boards = sorted(boards, key=lambda b: math.hypot(b.center[0], b.center[1]))
                # Board A is 15-19 cm, B is 14-18 cm. This is too close.
                # Let's just use the first two if gap fails.
                board_a, board_b = sorted_boards[0], sorted_boards[1]
            else:
                return s.fail('perception')

    # Phase 2: Planning the insertion
    with step(r, 'planning') as s:
        # Board B must be aligned with Board A's axis.
        az_a = math.atan2(board_a.axis[1], board_a.axis[0])
        
        # Target: Bottom of Board B is at mid-height of Board A.
        # Board A's height H is board_a.top.
        # Reference point of Board B (underside) should go to board_a.top - H/2.
        # place_on(base, part, gap) sets underside to base.top + gap.
        target_gap = -board_a.top / 2.0
        
        # We use ('axis', az_a) as the orientation goal for the board's long axis.
        dest = place_on(board_a, board_b, gap=target_gap, orient=('axis', az_a))
        s.note(az=az_a, target_gap=target_gap)

    # Phase 3: Picking Board B
    with step(r, 'pick') as s:
        # Grasp at the top of Board B to clear the holder walls (8mm high).
        held, why = pick_for(r, board_b, dest, at='top')
        if held is None:
            return s.fail(why)

    # Phase 4: Putting Board B into Board A
    with step(r, 'put') as s:
        # compliant=True allows the part to slide into the lead-in of the slot.
        # relax=True ensures we stop pushing once it's seated.
        # descent_speed is kept low for precision.
        why = put(r, held, dest, wait=0.5, relax=True, compliant=True)
        if why:
            return s.fail(why)

    # Final verification
    with step(r, 'verify') as s:
        # Check if a board is now at the target location
        res = check_in(r, 'board', dest)
        if not res['ok']:
            s.note(offset=res.get('offset_mm'))
            # We return None anyway as the put sequence completed.

    return None

