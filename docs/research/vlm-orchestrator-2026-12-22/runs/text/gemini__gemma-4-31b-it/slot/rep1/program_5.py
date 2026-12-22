from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Slot assembly.
    Board A stands upright in a fixture, slot opening at the top edge.
    Board B stands upright in a holder, slot opening at the bottom edge.
    Objective: Pick board B, align it across board A, and lower it so that the slots engage.
    """
    
    # 1. Perception: Identify board A and board B
    # Board A's slot opens at the top, so it will have a 'gap' seen by the camera.
    # Board B's slot opens at the bottom, so it will appear as a solid top edge.
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')
        
        board_a = None
        board_b = None
        
        for b in boards:
            # The extra fields for a board are in a dictionary called 'board'.
            # Board A has a gap at the top; Board B does not.
            if b.board.get('gap') is not None:
                board_a = b
            else:
                board_b = b
        
        if board_a is None or board_b is None:
            return s.fail('perception')
            
        s.note(a_center=board_a.center, a_axis=board_a.axis, b_center=board_b.center)

    # 2. Planning the Destination for Board B
    # Board B must be placed crosswise (perpendicular) to Board A.
    # B's center (xy) should coincide with A's center.
    # B's underside (reference point) should be on the table (z=0).
    target_xy = board_a.center
    target_az = board_a.axis + math.pi / 2
    
    # We specify the target orientation in the Place so pick_for can verify reachability.
    # We use 'axis' as the feature for the board's orientation.
    dest_b = place_at(
        xy=target_xy, 
        z=0.0, 
        hover=0.12,
        orient=('axis', target_az)
    )

    # 3. Pick Board B
    with step(r, 'pick_b') as s:
        # Board B is in a holder with 8mm walls. 
        # Pick from the top to avoid colliding with the holder walls.
        # ref_z=0.0 because the bottom of the board is at table height.
        held, why = pick_for(r, board_b, dest_b, at='top', ref_z=0.0)
        if held is None:
            return s.fail(why)

    # 4. Assemble Board B into Board A
    with step(r, 'assemble') as s:
        # Use the destination's poses to get the target TCP pose.
        poses = dest_b.poses(held)
        if not poses:
            return s.fail('unreachable')
        pose = poses[0]
        
        # Carry B over A, ensuring the axis is perpendicular to A's.
        # 'turn' in carry() specifies the target azimuth for the part's axis.
        carry(r, held, pose, turn=target_az, height=dest_b.hover)
        
        # Lower B into A.
        # compliant=True is critical for the 1mm clearance slot assembly to avoid jamming.
        # Slow speed (0.01 m/s) improves stability during the lead-in.
        lower(r, held, pose, turn=target_az, speed=0.01, compliant=True)
        
        # Release the board.
        let_go(r, held)

    # Final verification
    with step(r, 'verify') as s:
        # Check if a board is now present at the destination.
        check = check_in(r, 'board', dest_b)
        if not check['ok']:
            s.note(check_in_failed=True)

    return None

