from lib3 import *

def run(r, sk, **options):
    """
    Task: Slot assembly of two boards A and B.
    Board A is fixed and has a slot open at the top edge.
    Board B is in a holder and has a slot open at the bottom edge.
    The goal is to pick B, align it crosswise over A, and slide it into the slot.
    """
    
    # Board thickness is specified as 7 mm in the task description.
    BOARD_THICKNESS = 0.007

    with step(r, 'perception') as s:
        # Look for the boards in the scene.
        sc = see(r)
        boards = sc.all('board')
        
        if len(boards) < 2:
            return s.fail('perception')
        
        # Board A has its slot at the top edge, which is visible to the camera.
        # Board B has its slot at the bottom edge, which is not visible.
        board_a = next((b for b in boards if b.slot is not None), None)
        board_b = next((b for b in boards if b.slot is None), None)
        
        # We need both boards to proceed.
        if board_a is None or board_b is None:
            return s.fail('perception')

    # Create a SlotPlace for inserting Board B into Board A.
    # The align parameter specifies the height above the seat where the robot 
    # looks again to correct the offset before the final descent.
    # The default is the board's height (~4cm). We increase this to 10cm 
    # (similar to the human's ~16cm in sk) to ensure a clearer view for the 
    # camera during the alignment correction, reducing the chance of the 
    # board hitting the fixture or board A if the initial perception is noisy.
    try:
        sp = place_in_slot(
            board=board_a, 
            part=board_b, 
            thickness=BOARD_THICKNESS, 
            align=0.1, 
            verify=True
        )
    except ValueError:
        # Handle cases where slot data might be missing despite the check.
        return 'perception'

    with step(r, 'pick') as s:
        # pick_for plans the grasp on Board B specifically for the SlotPlace insertion.
        # It ensures the gripper is high enough to clear the holder and doesn't 
        # interfere with the insertion.
        held, why = pick_for(r, board_b, sp)
        if held is None:
            return s.fail(why)

    with step(r, 'put') as s:
        # put executes the lift, the move to A, the alignment correction, 
        # and the compliant descent into the slot.
        why = put(r, held, sp)
        if why:
            return s.fail(why)

    return None

