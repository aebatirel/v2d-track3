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
    # Based on API_v3.md, 'board' parts have extra fields grouped under the 'board' attribute.
    # Board A's slot is visible from above (the "gap"), so b.board.slot should be populated.
    # Board B's slot is at the bottom, so the camera sees a solid top edge (b.board.slot is None).
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')
        
        board_a = None
        board_b = None
        
        for b in boards:
            # Access the slot through the 'board' attribute as per the 'extra fields' documentation
            if hasattr(b, 'board') and b.board.slot is not None:
                board_a = b
            else:
                board_b = b
        
        if board_a is None or board_b is None:
            return s.fail('perception')
            
        s.note(a_center=board_a.center, a_axis=board_a.board.axis if hasattr(board_a, 'board') else board_a.axis, 
               b_center=board_b.center)

    # 2. Planning the Destination for Board B
    # The target position for the bottom center of Board B is the slot location of Board A.
    target_xy = board_a.board.slot
    
    # The crossing angle must be 90 degrees relative to Board A's axis.
    # Use the axis provided in the board's extra fields.
    axis_a = board_a.board.axis
    angle_a = math.atan2(axis_a[1], axis_a[0])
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
        # Grasping at 'mid' height (approx 20mm) is well above the holder walls.
        # ref_z=0.0 because the board's bottom edge is resting on the table in the holder.
        held, why = pick_for(r, board_b, dest_b, at='mid', ref_z=0.0)
        if held is None:
            return s.fail(why)

    # 4. Assemble Board B into Board A
    with step(r, 'assemble') as s:
        # We use compliant=True to allow the board to slide into the slot via the lead-in.
        # A longer wait time ensures the board is fully seated before releasing.
        why = put(r, held, dest_b, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

