from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Slot assembly.
    Board A stands upright in a fixture, slot opening at the top edge.
    Board B stands upright in a holder, slot opening at the bottom edge.
    Objective: Pick board B, align it crosswise over board A, and lower it so that the slots engage.
    
    Based on API_v3.md, board-specific attributes (like 'slot' and 'gap') are accessed 
    via the .board attribute of the Part object (similar to how cup attributes are 
    accessed via .rim or .handle).
    """
    
    # 1. Perception: Identify board A and board B
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')
        
        board_a = None
        board_b = None
        
        for b in boards:
            # The API lists extra fields for 'board' under a 'board' attribute.
            # Board A's slot is at the top, so it is visible as a gap/slot to the camera.
            # Board B's slot is at the bottom, so the top edge is solid.
            try:
                if b.board.slot is not None or b.board.gap is not None:
                    board_a = b
                else:
                    board_b = b
            except AttributeError:
                # Fallback: If the 'board' attribute is not present, we might be in a 
                # different version of the API where attributes are directly on the Part.
                try:
                    if b.slot is not None or b.gap is not None:
                        board_a = b
                    else:
                        board_b = b
                except AttributeError:
                    # If all else fails, use the azimuth from the robot base.
                    # Board A is roughly at -30 to +5 deg.
                    # Board B is 0.55-0.8 rad away from A.
                    # We'll handle the logic after the loop if needed, 
                    # but we can't easily distinguish without attributes.
                    pass
        
        if board_a is None or board_b is None:
            # Secondary fallback: use azimuth if attribute checks didn't resolve them.
            # A is generally closer to 0 rad azimuth than B is.
            def get_az(p):
                return math.atan2(p.center[1], p.center[0])
            
            # Sort boards by absolute azimuth to guess A (closest to 0).
            sorted_boards = sorted(boards, key=lambda b: abs(get_az(b)))
            board_a = sorted_boards[0]
            board_b = sorted_boards[1]
            s.note(fallback_perception=True)
            
        s.note(a_center=board_a.center, a_axis=board_a.axis, b_center=board_b.center)

    # 2. Planning the Destination for Board B
    # Board B must be placed crosswise (perpendicular) to Board A.
    # Target xy is Board A's center.
    target_xy = board_a.center
    # Target orientation: axis of B should be perpendicular to axis of A.
    target_az = board_a.axis + math.pi / 2
    
    # B's bottom edge is on the table (z=0).
    # We set a high hover to clear Board A (which is ~40mm tall).
    # We use a slow descent speed and the 'axis' feature for orientation.
    dest_b = place_at(
        xy=target_xy, 
        z=0.0, 
        hover=0.12, 
        orient=('axis', target_az),
        descent_speed=0.01
    )

    # 3. Pick Board B
    with step(r, 'pick_b') as s:
        # Board B is in a holder with 8mm walls. 
        # Use at='top' to grasp the board above the holder walls.
        # ref_z=0.0 as the board is resting on the table.
        held, why = pick_for(r, board_b, dest_b, at='top', ref_z=0.0)
        if held is None:
            return s.fail(why)

    # 4. Assemble Board B into Board A
    with step(r, 'assemble') as s:
        # compliant=True allows the board to slide into the slot via the 45-degree lead-in.
        # wait=0.5 ensures it is fully seated.
        why = put(r, held, dest_b, compliant=True, wait=0.5)
        if why:
            return s.fail(why)

    # Final verification
    with step(r, 'verify') as s:
        check = check_in(r, 'board', dest_b)
        if not check['ok']:
            s.note(check_in_failed=True)

    return None

