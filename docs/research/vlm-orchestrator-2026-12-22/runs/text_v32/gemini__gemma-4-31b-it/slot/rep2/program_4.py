from lib3 import *

def run(r, sk, **options):
    """
    Task: Slot assembly of two boards A and B.
    Board A is fixed and has a slot open at the top edge.
    Board B is in a holder and has a slot open at the bottom edge.
    The goal is to pick B, align it crosswise over A, and slide it into the slot.
    """
    
    # Board thickness specified as 7 mm in the task description.
    BOARD_THICKNESS = 0.007

    with step(r, 'perception') as s:
        # Look for the boards in the scene.
        sc = see(r)
        boards = sc.all('board')
        
        if len(boards) < 2:
            return s.fail('perception')
        
        # Board A's slot opens at the top edge and is visible to the camera.
        # Board B's slot opens at the bottom edge and is not visible.
        board_a = next((b for b in boards if b.slot is not None), None)
        board_b = next((b for b in boards if b.slot is None), None)
        
        if board_a is None or board_b is None:
            return s.fail('perception')

    # Create a SlotPlace for inserting Board B into Board A.
    # align: The height of the bottom edge of Board B above the table 
    # during the alignment correction phase. 
    # We use 0.05m (5cm), which is ~1.2x the board height, mirroring the human's 
    # relative height in sk and ensuring the pose is reachable.
    try:
        sp = place_in_slot(
            board=board_a, 
            part=board_b, 
            thickness=BOARD_THICKNESS, 
            align=0.05, 
            verify=True
        )
    except ValueError as e:
        r.log(f"SlotPlace error: {e}")
        return 'perception'

    with step(r, 'pick') as s:
        # pick_for plans the grasp on Board B specifically for the SlotPlace insertion.
        # This ensures the gripper is positioned to avoid collisions during insertion.
        held, why = pick_for(r, board_b, sp)
        if held is None:
            return s.fail(why)

    with step(r, 'put') as s:
        # put executes the sequence: lift, carry to A, align/correct offset, 
        # and compliant descent into the slot.
        why = put(r, held, sp)
        if why:
            return s.fail(why)

    return None
