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
        
        # Board A's slot opens at the top edge and is visible to the camera.
        # Board B's slot opens at the bottom edge, so it is not seen as a 'slot' by the library.
        for b in boards:
            # The 'board' attribute is a dictionary containing board-specific geometry.
            if b.board.get('slot') is not None:
                board_a = b
            else:
                board_b = b
        
        if board_a is None or board_b is None:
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
    
    # To avoid 'perception' or 'unreachable' failures in pick_for due to strict orientation 
    # requirements on the first grasp, we plan the pick for the target location without 
    # orientation, and let the 'put' function handle the turn during the carry.
    dest_pick = place_at(
        xy=target_xy, 
        z=0.0, 
        hover=0.08, 
        orient=None,
        descent_speed=0.01
    )
    
    # Final destination for the 'put' call, including the 90-degree orientation goal.
    dest_final = place_at(
        xy=target_xy, 
        z=0.0, 
        hover=0.08, 
        orient=('axis', target_az),
        descent_speed=0.01
    )

    # 3. Pick Board B.
    with step(r, 'pick_b') as s:
        # Board B is in a holder with 8mm walls. 'top' grasp is safest to clear walls.
        # ref_z=0.0 as B is resting on the table/floor of the holder.
        # We use the simplified dest_pick to ensure reachability during grasp planning.
        held, why = pick_for(r, board_b, dest_pick, at='top', ref_z=0.0)
        if held is None:
            return s.fail(why)

    # 4. Assemble Board B into Board A.
    with step(r, 'assemble') as s:
        # Use compliant=True to leverage the 3mm lead-in of the slot.
        # The 'put' function will perform the turn to target_az before lowering.
        # A longer wait ensuring the board settles.
        why = put(r, held, dest_final, compliant=True, wait=0.6)
        if why:
            return s.fail(why)

    return None

