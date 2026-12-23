from lib3 import *

def run(r, sk, **options):
    """
    Task: Slot Assembly
    Board A stands in a fixture with a slot at the top.
    Board B stands in a holder with a slot at the bottom.
    The goal is to lift B and insert it into A's slot so that they are crosswise and B is seated.
    """
    
    # 1. Perception: Find board A and board B.
    # Board A has the slot on top (seen by the camera).
    # Board B has the slot on the bottom (not seen on the top edge).
    with step(r, 'look') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')
        
        # Board A is the one where the slot is detected on the top edge.
        board_a = next((b for b in boards if b.slot is not None), None)
        # Board B is the other board (slot is at the bottom).
        board_b = next((b for b in boards if b.slot is None), None)
        
        if board_a is None or board_b is None:
            # If we can't distinguish them, we can't proceed.
            return s.fail('perception')
    
    # 2. Plan the Slot Place.
    # We use the thickness from the task description (7 mm).
    # We use the descent profile and duration from the human demonstration (sk).
    # The human's board was larger, but the normalized profile (s, h_over_h0) 
    # is applicable to the robot's scale.
    thickness = 0.007
    T = sk['descent_s']
    profile = (sk['descent_profile']['s'], sk['descent_profile']['h_over_h0'])
    
    # place_in_slot creates a SlotPlace targeting board_a with board_b.
    # It defines the grasp for board_b and the insertion logic.
    sp = place_in_slot(
        board_a, 
        board_b, 
        thickness=thickness, 
        profile=profile, 
        T=T
    )
    
    # 3. Pick Board B.
    # pick_for(r, board_b, sp) will plan a grasp near the top of board_b,
    # which ensures it clears the 8mm holder walls when lifted.
    with step(r, 'pick') as s:
        held, why = pick_for(r, board_b, sp)
        if held is None:
            return s.fail(why)
            
    # 4. Put Board B into Board A.
    # put(r, held, sp) for a SlotPlace performs:
    # - Lift B straight up.
    # - Carry it above the slot and align it.
    # - Descend using the specified profile and T.
    # - Search along the axis if it encounters resistance (jamming).
    # - Release and verify the crossing.
    with step(r, 'put') as s:
        why = put(r, held, sp)
        if why:
            return s.fail(why)
            
    # Task completed.
    return None

