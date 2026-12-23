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
        
        # Board A's slot opens at the top edge and is visible to the camera (gap in top edge).
        # Board B's slot opens at the bottom edge and is not visible from above.
        board_a = next((b for b in boards if b.slot is not None), None)
        board_b = next((b for b in boards if b.slot is None), None)
        
        if board_a is None or board_b is None:
            return s.fail('perception')

    # Create a SlotPlace for inserting Board B into Board A.
    # 'align' is the height of Board B's bottom edge above the table during alignment.
    # Board A height is 38-45 mm. We use 0.07m (7cm) to ensure plenty of clearance
    # above Board A during the vision-based alignment phase, preventing premature
    # contact or occlusions that could lead to a 'dropped' failure.
    try:
        sp = place_in_slot(
            board=board_a, 
            part=board_b, 
            thickness=BOARD_THICKNESS, 
            align=0.07, 
            verify=True
        )
    except ValueError as e:
        r.log(f"SlotPlace error: {e}")
        return 'perception'

    with step(r, 'pick') as s:
        # pick_for plans the grasp on Board B specifically for the SlotPlace insertion.
        # It grips the part near its top edge, off-center, so the gripper doesn't
        # collide with Board A during the descent.
        held, why = pick_for(r, board_b, sp)
        if held is None:
            return s.fail(why)

    with step(r, 'put') as s:
        # put executes the sequence: 
        # 1. Lift B straight up from the holder.
        # 2. Carry it above Board A and rotate it to be crosswise (90 deg).
        # 3. Lower to the 'align' height (0.07m).
        # 4. Use the camera to correct the horizontal offset.
        # 5. Compliantly descend into the slot until seated on the table.
        # 6. Release and verify the crossing angle.
        why = put(r, held, sp)
        if why:
            return s.fail(why)

    return None
