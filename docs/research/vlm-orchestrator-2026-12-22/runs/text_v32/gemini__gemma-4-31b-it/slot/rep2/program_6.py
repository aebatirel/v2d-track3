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
    # Previous attempts with align=0.07m resulted in 'unreachable' failures,
    # likely because the robot arm (SO-101) could not maintain a vertical 
    # orientation at that height given the radial distance to the boards.
    #
    # We set align to slightly above Board A's top edge. Board A height H is 38-45 mm.
    # Using board_a.top + 1 cm provides enough clearance to avoid premature 
    # collision while keeping the robot's tool center point (TCP) lower 
    # and more likely to be within the reachable workspace.
    try:
        align_height = board_a.top + 0.01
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
        # It typically grips the part near its top edge and off-center to avoid
        # collisions with the fixed Board A during the final insertion.
        held, why = pick_for(r, board_b, sp)
        if held is None:
            return s.fail(why)

    with step(r, 'put') as s:
        # put executes the complex insertion sequence:
        # 1. Lifts B straight up from the holder.
        # 2. Carries it above Board A, rotating it 90 degrees to be crosswise.
        # 3. Lowers it to the 'align' height.
        # 4. Corrects the horizontal offset using the camera.
        # 5. Compliantly descends into the slot until Board B is seated on the table.
        # 6. Releases and verifies the final crossing angle.
        why = put(r, held, sp)
        if why:
            return s.fail(why)

    return None
