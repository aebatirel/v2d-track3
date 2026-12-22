from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Slot assembly.
    Two flat boards A and B with half-height slots slide into each other crosswise.
    Board A is fixed in a fixture, slot opens at the top.
    Board B is in a holder, slot opens at the bottom.
    Goal: Pick Board B, align it 90 degrees to Board A's axis, and lower it into the slot.
    """

    # 1. Perception: Identify board A and board B.
    # Based on the error from the previous attempt, 'board' extra fields are stored 
    # in a dictionary accessible via the .board attribute of the Part object.
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')
        
        board_a = None
        board_b = None
        
        for b in boards:
            # Board A's slot is visible from above (the "gap"), so it's listed in the 'slot' field.
            # Board B's slot is at the bottom, so the camera sees a solid top edge.
            if hasattr(b, 'board') and isinstance(b.board, dict) and b.board.get('slot') is not None:
                board_a = b
            elif hasattr(b, 'board') and not isinstance(b.board, dict) and getattr(b.board, 'slot', None) is not None:
                board_a = b
            else:
                board_b = b
        
        if board_a is None or board_b is None:
            return s.fail('perception')
            
        # Extract the slot position and board axis for target planning.
        # Using the dict access as indicated by the previous AttributeError.
        if isinstance(board_a.board, dict):
            target_xy = board_a.board['slot']
            axis_a_vec = board_a.board['axis']
        else:
            target_xy = board_a.board.slot
            axis_a_vec = board_a.board.axis

        s.note(a_center=board_a.center, a_axis=axis_a_vec, b_center=board_b.center)

    # 2. Planning the Destination for Board B.
    # The target position for the underside center of Board B is the slot location of Board A.
    angle_a = math.atan2(axis_a_vec[1], axis_a_vec[0])
    target_az = angle_a + math.pi / 2  # Perpendicular crossing angle.
    
    # Board B is seated when its bottom edge is on the table (z=0).
    # We use a hover height to clear board A (H is ~40mm) and a slow descent speed.
    dest_b = place_at(
        xy=target_xy, 
        z=0.0, 
        hover=0.10, 
        orient=('axis', target_az),
        descent_speed=0.01
    )

    # 3. Pick Board B.
    with step(r, 'pick_b') as s:
        # Board B is in a holder with 8mm walls. 
        # Grasping at 'mid' height (approx 20mm) is safely above the holder walls.
        # ref_z=0.0 because the board's bottom edge is resting on the table.
        held, why = pick_for(r, board_b, dest_b, at='mid', ref_z=0.0)
        if held is None:
            return s.fail(why)

    # 4. Assemble Board B into Board A.
    with step(r, 'assemble') as s:
        # Use compliant=True to allow the board to slide into the slot via the lead-in.
        # A longer wait ensures the board is fully seated.
        why = put(r, held, dest_b, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None
