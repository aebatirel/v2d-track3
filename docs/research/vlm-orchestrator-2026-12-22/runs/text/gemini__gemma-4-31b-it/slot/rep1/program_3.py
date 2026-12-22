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
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')
        
        # Board A's slot opens at its top edge, so the camera sees a gap.
        # Board B's slot opens at its bottom edge, so its top edge is solid.
        board_a = None
        board_b = None
        
        for b in boards:
            # The board attributes are in a dictionary called 'board'
            board_data = getattr(b, 'board', {})
            if isinstance(board_data, dict) and board_data.get('gap') is not None:
                board_a = b
                break
        
        # Board B is the board without the visible top gap.
        if board_a:
            for b in boards:
                if b != board_a:
                    board_b = b
                    break
        else:
            # Fallback: if gap detection fails, we can't reliably distinguish.
            # But based on the description, the gap is the primary identifier.
            return s.fail('perception')
            
        if not board_a or not board_b:
            return s.fail('perception')
        
        s.note(a_center=board_a.center, a_axis=board_a.axis, b_center=board_b.center)

    # 2. Planning the Destination for Board B
    # Board B must be placed crosswise to Board A, with B's bottom on the table.
    # Reference point for B is the middle of its underside.
    # Target: B's center (xy) = A's center (xy), B's bottom z = 0.
    # Target orientation: B's axis perpendicular to A's axis.
    
    target_xy = board_a.center
    target_az = board_a.axis + math.pi / 2
    
    # We use a hover height (12cm) to clear both the holder and Board A's top.
    dest_b = place_at(
        xy=target_xy, 
        z=0.0, 
        hover=0.12
    )

    # 3. Pick Board B
    with step(r, 'pick_b') as s:
        # Board B is resting in a holder on the table.
        # ref_z=0.0 indicates the reference point (underside) is at table height.
        held, why = pick_for(r, board_b, dest_b, ref_z=0.0)
        if held is None:
            return s.fail(why)

    # 4. Assemble Board B into Board A
    # We use low-level carry and lower to explicitly control the final azimuth (turn).
    # The slots have a 1mm clearance and a 45-degree lead-in.
    with step(r, 'assemble') as s:
        # Get a valid pose for the destination.
        poses = dest_b.poses(held)
        if not poses:
            return s.fail('unreachable')
        pose = poses[0]
        
        # Carry B over A, turning it to be perpendicular to A.
        # turn=target_az sets the board's long axis to that azimuth.
        carry(r, held, pose, turn=target_az, height=dest_b.hover)
        
        # Lower B into A. compliant=True allows for small misalignments to be
        # resolved by the lead-in and the physics of the slot.
        # Slow descent speed ensures stability.
        lower(r, held, pose, turn=target_az, speed=0.01, compliant=True)
        
        # Release the board.
        let_go(r, held)

    # Final verification: ensure board B is near the target
    with step(r, 'verify') as s:
        check = check_in(r, 'board', dest_b)
        if not check['ok']:
            s.note(check_in_failed=True)

    return None

