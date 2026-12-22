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
    # According to API_v3.md:
    # - Boards are 'board' kind.
    # - A board Part has attributes: axis, normal, center, top, length, gap, gap_at, slot.
    # - Board A's slot opens at the top, so the camera sees the gap (b.slot is not None).
    # - Board B's slot opens at the bottom, so the top edge is solid (b.slot is None).
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')
        
        board_a = None
        board_b = None
        
        for b in boards:
            if b.slot is not None:
                board_a = b
            else:
                board_b = b
        
        if board_a is None or board_b is None:
            return s.fail('perception')
            
        s.note(a_center=board_a.center, a_axis=board_a.axis, b_center=board_b.center)

    # 2. Planning the Destination for Board B
    # Board B must be placed crosswise (perpendicular) to Board A.
    # B's center (xy) should coincide with A's center.
    # B's underside (reference point) should be on the table (z=0).
    target_xy = board_a.center
    target_az = board_a.axis + math.pi / 2
    
    # We specify the target orientation in the Place so pick_for can verify reachability.
    # 'axis' is the feature used for boards.
    # We use a slow descent speed for the precise slot alignment.
    # Board B is placed at z=0 (bottom edge on table).
    dest_b = place_at(
        xy=target_xy, 
        z=0.0, 
        hover=0.10,
        orient=('axis', target_az),
        descent_speed=0.01
    )

    # 3. Pick Board B
    with step(r, 'pick_b') as s:
        # Board B is in a holder with 8mm walls. 
        # Use at='top' to grasp the board above the holder walls.
        # ref_z=0.0 as the board is resting on the table.
        held, why = pick_for(r, board_b, dest_b, at='top', ref_z=0.0)
        if held is None:
            return s.fail(why)

    # 4. Assemble Board B into Board A
    with step(r, 'assemble') as s:
        # Use the put library function which handles the carry and the lowering.
        # compliant=True is essential for the 1mm clearance slot assembly to avoid jamming
        # and to allow the 45-degree lead-in to guide the board.
        # The descent speed is controlled by dest_b.descent_speed.
        # wait=0.5 ensures the board is fully seated before the gripper opens.
        why = put(r, held, dest_b, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    # Final verification: look and check if a board is at the target
    with step(r, 'verify') as s:
        # Folding the arm away is handled by put(), so we can see.
        check = check_in(r, 'board', dest_b)
        if not check['ok']:
            s.note(check_in_failed=True)

    return None

