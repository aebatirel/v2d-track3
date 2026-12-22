from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Insert Board B into Board A to form a cross.
    Board A is fixed in a fixture and has a slot opening at the top.
    Board B is in a holder and has a slot opening at the bottom.
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        boards = sc.all('board')
        if len(boards) < 2:
            return s.fail('perception')

        # Board A is fixed in a fixture at azimuth between -30 and +5 degrees.
        # Board B is in a holder, 0.55-0.8 rad away from A.
        # We identify Board A as the one closest to azimuth 0 (X-axis).
        sorted_boards = sorted(boards, key=lambda b: abs(math.atan2(b.center[1], b.center[0])))
        board_a = sorted_boards[0]
        board_b = sorted_boards[1]
        
        s.note(board_a_center=board_a.center, board_b_center=board_b.center)

    # Phase 2: Planning
    with step(r, 'planning') as s:
        # Access board geometry.
        # Board A's axis determines the orientation of the cross.
        axis_a = board_a.axis
        top_a = board_a.top
        
        # Long axis azimuth of Board A
        az_a = math.atan2(axis_a[1], axis_a[0])
        
        # Board B must be perpendicular to Board A to form a cross.
        az_b_goal = az_a + math.pi / 2
        
        # The reference point of Board B is its underside.
        # The slot of A is half-height (H/2), and B's slot is at the bottom.
        # To form a cross, B's underside should descend to the bottom of A's slot.
        z_goal = top_a / 2.0
        
        # Hover height should be clear of Board A's top edge.
        hover_height = top_a + 0.05
        
        # Create the final destination.
        # We use 'axis' as the feature for orientation to align B perpendicular to A.
        dest = place_at(
            xy=board_a.center,
            z=z_goal,
            hover=hover_height,
            orient=('axis', az_b_goal),
            descent_speed=0.01  # Slow descent for tight insertion
        )
        s.note(target_az=az_b_goal, z_goal=z_goal, hover=hover_height)

    # Phase 3: Picking Board B
    with step(r, 'pick') as s:
        # Board B is in a holder with 8mm walls. 
        # Grasping at the top ('top') is essential to clear the holder walls.
        # We use a simple dummy place for the pick_for search to avoid restrictive
        # grasp constraints that might cause 'grasp_miss' in the holder.
        pick_dest = place_at(board_b.center, z=0.0)
        
        # Try picking from the top first.
        held, why = pick_for(r, board_b, pick_dest, at='top')
        if held is None:
            # Fallback to 'auto' if 'top' fails.
            held, why = pick_for(r, board_b, pick_dest, at='auto')
            if held is None:
                return s.fail(why)

    # Phase 4: Putting Board B into Board A
    with step(r, 'put') as s:
        # Insertion into a tight slot requires compliance and a slow descent.
        # compliant=True allows the board to slide into the lead-in.
        # relax=True prevents pushing too hard once seated.
        why = put(
            r, held, dest, 
            wait=0.5, 
            relax=True, 
            compliant=True
        )
        if why:
            return s.fail(why)

    # Final verification
    with step(r, 'verify') as s:
        # Check if a board is now at the target location.
        res = check_in(r, 'board', dest)
        if not res['ok']:
            s.note(offset=res.get('offset_mm'))
        else:
            s.note(ok=True)

    return None

