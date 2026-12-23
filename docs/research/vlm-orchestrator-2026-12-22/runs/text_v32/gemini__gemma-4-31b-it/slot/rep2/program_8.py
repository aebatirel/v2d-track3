from lib3 import *

def run(r, sk, **options):
    """
    Task: Slot assembly of two boards A and B.
    Board A is fixed in a fixture and has a slot open at its top edge.
    Board B is in a holder and has a slot open at its bottom edge.
    The goal is to pick Board B, align it crosswise over Board A, and slide it into the slot.
    """
    
    # Board thickness specified as 7 mm in the task description.
    BOARD_THICKNESS = 0.007

    with step(r, 'perception') as s:
        # Look for the boards in the scene.
        sc = see(r)
        boards = sc.all('board')
        
        if len(boards) < 2:
            return s.fail('perception')
        
        # Board A's slot opens at the top edge and is visible to the camera as a gap.
        # Board B's slot opens at the bottom edge and is not visible from above.
        board_a = next((b for b in boards if b.slot is not None), None)
        board_b = next((b for b in boards if b.slot is None), None)
        
        if board_a is None or board_b is None:
            return s.fail('perception')

    # Create a SlotPlace for inserting Board B into Board A.
    # The 'align' parameter is the height of Board B's bottom edge above the table
    # during the vision-based alignment phase.
    #
    # In a previous run, a 'dropped' failure occurred where the alignment phase reported
    # a very small shift, but the actual descent was off by ~11mm. This discrepancy 
    # strongly suggests that the camera view was either obstructed by the gripper 
    # or suffered from parallax error because the alignment height was too low.
    #
    # To resolve this, we increase the 'align' height to further separate the 
    # board edges from the gripper in the camera's view.
    #
    # height H is ~4 cm. align = board_a.top + 0.02m (approx 6-6.5 cm) is high enough 
    # to reduce obstruction and parallax, but low enough to avoid 'unreachable' 
    # failures given the robot's radial distance from the base (14-19 cm).
    try:
        align_height = board_a.top + 0.02
        sp = place_in_slot(
            board=board_a, 
            part=board_b, 
            thickness=BOARD_THICKNESS, 
            align=align_height, 
            verify=True
        )
    except ValueError as e:
        r.log(f"SlotPlace error: {e}")
        return 'perception'

    with step(r, 'pick') as s:
        # pick_for plans a top-down grasp on Board B specifically for the SlotPlace.
        # It grips the part near its top edge and off-center so the gripper 
        # does not collide with the fixed Board A during the final insertion.
        held, why = pick_for(r, board_b, sp)
        if held is None:
            return s.fail(why)

    with step(r, 'put') as s:
        # put executes the insertion sequence for a SlotPlace:
        # 1. Lifts B straight up from the holder.
        # 2. Carries it above Board A, rotating it 90 degrees to be crosswise.
        # 3. Lowers it to the 'align' height.
        # 4. Uses the camera to correct the horizontal offset.
        # 5. Performs a compliant descent into the slot until Board B is seated.
        # 6. Releases and verifies the final crossing angle.
        why = put(r, held, sp)
        if why:
            return s.fail(why)

    return None
