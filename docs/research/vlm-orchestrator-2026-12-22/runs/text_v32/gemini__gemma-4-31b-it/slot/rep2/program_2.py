from lib3 import *

def run(r, sk, **options):
    """
    Task: Slot assembly of two boards A and B.
    Board A is fixed and has a slot open at the top.
    Board B is in a holder and has a slot open at the bottom.
    We need to pick B and insert it into A crosswise.
    """
    
    # Board thickness is given as 7 mm.
    BOARD_THICKNESS = 0.007

    with step(r, 'perception') as s:
        # Look for the boards in the scene.
        sc = see(r)
        boards = sc.all('board')
        
        if len(boards) < 2:
            return s.fail('perception')
        
        # Board A is the one with the slot visible at the top edge.
        # Board B's slot is at the bottom, so it should not be seen by the camera.
        board_a = next((b for b in boards if b.slot is not None), None)
        board_b = next((b for b in boards if b.slot is None), None)
        
        # We must distinguish A and B to use place_in_slot.
        # If we can't find a board with a slot (A) and one without (B), we fail perception.
        if board_a is None or board_b is None:
            return s.fail('perception')

    # Create a SlotPlace for inserting Board B into Board A.
    # place_in_slot handles the complex geometry of this task:
    # - Planning a grasp on B's top edge.
    # - Vertical lift to clear the holder walls.
    # - Orientation to be crosswise (90 deg) to A.
    # - Compliant descent and searching to align the slots.
    try:
        sp = place_in_slot(
            board=board_a, 
            part=board_b, 
            thickness=BOARD_THICKNESS, 
            verify=True
        )
    except ValueError:
        # This is a safety fallback if board_a.slot was unexpectedly missing.
        return 'perception'

    with step(r, 'pick') as s:
        # pick_for plans the grasp based on the SlotPlace's requirements.
        held, why = pick_for(r, board_b, sp)
        if held is None:
            return s.fail(why)

    with step(r, 'put') as s:
        # put executes the movement and the insertion process.
        why = put(r, held, sp)
        if why:
            return s.fail(why)

    return None

