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
    
    # 1. Perception: Identify board A and board B
    # Board A is fixed and has its slot open at the top, which the camera sees.
    # Board B is in a holder and has its slot open at the bottom.
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')
        
        board_a = None
        board_b = None
        
        # Board A's slot is visible from above, so board.slot will be a value.
        # Board B's slot is at the bottom, so board.slot should be None.
        for b in boards:
            if b.slot is not None:
                board_a = b
            else:
                board_b = b
        
        if board_a is None or board_b is None:
            # Fallback: if both have slots or neither, we can't distinguish easily.
            # But according to task description, only A's slot is at the top.
            return s.fail('perception')
            
        s.note(a_center=board_a.center, a_axis=board_a.axis, b_center=board_b.center)

    # 2. Planning the Destination for Board B
    # The target position for the bottom center of Board B is the slot location of Board A.
    target_xy = board_a.slot
    
    # The crossing angle must be 90 degrees relative to Board A's axis.
    # board_a.axis is the unit vector along the long edge of board A.
    angle_a = math.atan2(board_a.axis[1], board_a.axis[0])
    target_az = angle_a + math.pi / 2
    
    # Board B is seated when its bottom edge is on the table (z=0).
    # We set a hover height to clear board A (approx 40mm tall) and a slow descent speed.
    # 'axis' is the standard feature for boards to control their long-axis orientation.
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
        # Grasping at 'mid' height is well above the holder walls.
        # ref_z=0.0 because the board is resting on the table in the holder.
        held, why = pick_for(r, board_b, dest_b, at='mid', ref_z=0.0)
        if held is None:
            return s.fail(why)

    # 4. Assemble Board B into Board A
    with step(r, 'assemble') as s:
        # We use compliant=True to allow the board to slide into the slot via the lead-in.
        # We use a longer wait time to ensure the board is fully seated.
        why = put(r, held, dest_b, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None
