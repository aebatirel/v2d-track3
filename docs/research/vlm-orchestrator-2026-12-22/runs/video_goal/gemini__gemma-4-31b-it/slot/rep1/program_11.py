from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Insert Board B into Board A to form a cross.
    Board A: Fixed in a fixture, slot opens at the top (visible to camera).
    Board B: In a holder (8mm walls), slot opens at the bottom (not visible).
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # The boards might be identified as 'board' or 'block'
        boards = sc.all('board')
        if len(boards) < 2:
            blocks = sc.all('block')
            # Combine and filter for things that look like boards (thin/long)
            # In this task, there are only two target objects.
            all_candidates = boards + blocks
            if len(all_candidates) < 2:
                return s.fail('perception')
            boards = all_candidates[:2]

        # Identify Board A and Board B.
        # Board A is near azimuth 0 (-30 to +5 deg).
        # Board B is 0.55-0.8 rad away from A.
        # We distinguish them by the azimuth of their centers.
        def get_az(p):
            return math.atan2(p.center[1], p.center[0])
        
        # Board A is the one closer to the x-axis (azimuth 0).
        sorted_by_az = sorted(boards, key=lambda b: abs(get_az(b)))
        board_a = sorted_by_az[0]
        board_b = sorted_by_az[1]
        
        s.note(board_a_center=board_a.center, board_b_center=board_b.center)

    # Phase 2: Planning
    with step(r, 'planning') as s:
        # Use getattr for safety in case 'axis' is missing (e.g., if identified as block)
        # A 'board' should have axis, but if it's a 'block', we might need to estimate it.
        axis_a = getattr(board_a, 'axis', None)
        if axis_a is None:
            # If it's a block, we don't have an axis. 
            # However, 'board' parts usually have axis.
            # Let's assume the library identifies them correctly as boards.
            # If not, we have a problem.
            return s.fail('perception_axis_missing')

        az_a = math.atan2(axis_a[1], axis_a[0])
        
        # Board B must be perpendicular to Board A to form a cross.
        az_b_goal = az_a + math.pi / 2
        
        # Boards are standing upright; the reference point (underside center) 
        # should be at z=0.0 when seated on the table.
        z_goal = 0.0
        
        # Hover height should clear the top of Board A.
        # Board A height H is 38-45mm.
        top_a = getattr(board_a, 'top', 0.045)
        hover_height = top_a + 0.05
        
        # Destination: the center of Board A.
        # Orient the board B along the calculated goal azimuth.
        dest = place_at(
            xy=board_a.center,
            z=z_goal,
            hover=hover_height,
            orient=('axis', az_b_goal),
            descent_speed=0.01
        )
        s.note(target_az=az_b_goal, z_goal=z_goal, hover=hover_height)

    # Phase 3: Picking Board B
    with step(r, 'pick') as s:
        # Board B is in a holder with 8mm walls. 
        # We must grasp it at the top to lift it straight up.
        # track_max=None is used because the board might hang from the gripper.
        held, why = pick_for(r, board_b, dest, at='top', track_max=None)
        if held is None:
            # Fallback to 'auto' if 'top' fails.
            held, why = pick_for(r, board_b, dest, at='auto', track_max=None)
            if held is None:
                return s.fail(why)

    # Phase 4: Putting Board B into Board A
    with step(r, 'put') as s:
        # Board B's slot is at the bottom; Board A's slot is at the top.
        # Lowering B vertically into A.
        # compliant=True helps the board slide into the 45-degree lead-in.
        # relax=True stops the robot from applying excessive force when seated.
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
        # Check if a board is still present at the destination.
        res = check_in(r, 'board', dest)
        if not res['ok']:
            s.note(offset=res.get('offset_mm'))
        else:
            s.note(ok=True)

    return None

