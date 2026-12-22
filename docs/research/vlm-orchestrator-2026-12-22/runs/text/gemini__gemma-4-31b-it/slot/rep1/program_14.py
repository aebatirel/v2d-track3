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
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')
        
        board_a = None
        board_b = None
        
        # Board A's slot opens at the top edge and is visible as a gap in the seen points.
        # Board B's slot opens at the bottom edge, so the library won't find a 'slot' for it.
        for b in boards:
            # The API_v3.md says the board part has a 'board' field (a dict) with a 'slot' entry.
            if b.board.get('slot') is not None:
                board_a = b
            else:
                board_b = b
        
        if board_a is None or board_b is None:
            # Fallback: if both are seen without slots (unlikely) or both with, try distance/position.
            return s.fail('perception')
            
        # Target XY for B's center is the location of A's slot.
        target_xy = board_a.board['slot']
        # Use board A's axis to calculate the perpendicular target orientation for B.
        axis_a_vec = board_a.board['axis']
        
        s.note(a_center=board_a.center, a_axis=axis_a_vec, b_center=board_b.center, slot=target_xy)

    # 2. Planning the Destination for Board B.
    # Calculate azimuth perpendicular to Board A.
    angle_a = math.atan2(axis_a_vec[1], axis_a_vec[0])
    target_az = angle_a + math.pi / 2
    
    # Board B is seated when its bottom edge is on the table (z=0).
    # Use a hover height to clear board A and a slow descent speed for precision.
    # We use the 'axis' feature to orient the board perpendicular to Board A.
    dest_b = place_at(
        xy=target_xy, 
        z=0.0, 
        hover=0.08, 
        orient=('axis', target_az),
        descent_speed=0.01
    )

    # 3. Pick Board B.
    with step(r, 'pick_b') as s:
        # Board B is in a holder with 8mm walls. 
        # Grasping at 'mid' height (approx 20mm) is safely above the holder walls.
        # ref_z=0.0 because the board's bottom edge is resting on the table floor of the holder.
        held, why = pick_for(r, board_b, dest_b, at='mid', ref_z=0.0)
        if held is None:
            return s.fail(why)

    # 4. Assemble Board B into Board A.
    with step(r, 'assemble') as s:
        # Use compliant=True to allow the board to slide into the slot via the 3mm lead-in.
        # A longer wait ensures the board is fully seated.
        # The 'put' function handles the transition from hover to the target XY and Z.
        why = put(r, held, dest_b, compliant=True, wait=0.6)
        if why:
            return s.fail(why)

    return None

