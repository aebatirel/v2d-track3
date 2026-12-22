from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Slot assembly.
    Two flat boards A and B with slots slide into each other.
    Board A is fixed in a fixture with its slot open at the top.
    Board B is in a holder with its slot open at the bottom.
    Goal: Pick Board B, align it crosswise over Board A, and lower it until seated on the table.
    """
    
    # 1. Perception: Identify board A and board B
    # Based on the task description and traces:
    # Board A's slot is at the top (visible to camera), so it has a 'slot' attribute.
    # Board B's slot is at the bottom (hidden), so its 'slot' attribute is None.
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')
        
        board_a = None
        board_b = None
        
        for b in boards:
            # check for slot attribute (the gap seen from above)
            if getattr(b, 'slot', None) is not None:
                board_a = b
            else:
                board_b = b
        
        if board_a is None or board_b is None:
            return s.fail('perception')
            
        s.note(a_center=board_a.center, a_axis=board_a.axis, b_center=board_b.center)

    # 2. Planning the Destination for Board B
    # The target position for B's center is the slot location of board A.
    # If .slot is not available for some reason, fallback to .center.
    target_xy = board_a.slot if getattr(board_a, 'slot', None) else board_a.center
    
    # The crossing angle must be 90 degrees.
    # board_a.axis is the unit vector along the long edge of board A.
    angle_a = math.atan2(board_a.axis[1], board_a.axis[0])
    target_az = angle_a + math.pi / 2
    
    # Board B is seated when its bottom edge is on the table (z=0).
    # We use a hover height to clear board A (approx 40mm tall).
    # We set a slow descent speed to ensure the slot engages smoothly.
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
        # Grasping at 'mid' height (roughly 20mm) is well above the holder walls.
        # ref_z=0.0 because the board is resting on the table.
        held, why = pick_for(r, board_b, dest_b, at='mid', ref_z=0.0)
        if held is None:
            return s.fail(why)

    # 4. Assemble Board B into Board A
    with step(r, 'assemble') as s:
        # We use compliant=True to allow the board to slide into the slot via the 45-degree lead-in.
        # We use a longer wait time to ensure the board is fully seated.
        why = put(r, held, dest_b, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    return None

