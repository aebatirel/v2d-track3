from lib3 import *
import math

def run(r, sk, **options):
    """
    Task: Insert Board B into Board A to form a cross.
    Board A is fixed in a fixture, its slot opens at the top.
    Board B is in a holder, its slot opens at the bottom.
    Goal: Pick Board B from its holder and insert it vertically into Board A's slot.
    """

    # Phase 1: Perception
    with step(r, 'perception') as s:
        sc = see(r)
        # Identify the two boards. They should be typed as 'board'.
        boards = sc.all('board')
        if len(boards) < 2:
            # Fallback to blocks if board detection is incomplete, 
            # although the API typically labels these as 'board'.
            blocks = sc.all('block')
            all_candidates = boards + blocks
            if len(all_candidates) < 2:
                return s.fail('perception')
            boards = all_candidates[:2]

        # Distinguish Board A from Board B.
        # Board A's position is near azimuth 0 (-30 to +5 degrees).
        # Board B is significantly offset (0.55-0.8 rad).
        def get_az(p):
            return math.atan2(p.center[1], p.center[0])
        
        # The board closest to the x-axis is Board A.
        sorted_by_az = sorted(boards, key=lambda b: abs(get_az(b)))
        board_a = sorted_by_az[0]
        board_b = sorted_by_az[1]
        
        # Verify that we have 'board' objects to access the '.axis' attribute.
        if board_a.kind != 'board' or board_b.kind != 'board':
            return s.fail('perception_kind')
            
        s.note(board_a_center=board_a.center, board_b_center=board_b.center)

    # Phase 2: Planning
    with step(r, 'planning') as s:
        # Board A's orientation (unit vector along its length).
        axis_a = board_a.axis
        az_a = math.atan2(axis_a[1], axis_a[0])
        
        # To form a cross, Board B must be perpendicular to Board A.
        az_b_goal = az_a + math.pi / 2
        
        # The reference point for a board is the center of its underside.
        # It should rest on the table (z=0.0).
        z_goal = 0.0
        
        # Hover height must clear Board A's top edge (H is 38-45mm).
        top_a = board_a.top
        hover_height = top_a + 0.05
        
        # The target is the center of Board A, where the slot is located.
        # We specify the target orientation for Board B's axis.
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
        # We must grasp it at the top to clear the walls and lift it straight up.
        # track_max=None is used to avoid failure if the board hangs slightly.
        held, why = pick_for(r, board_b, dest, at='top', track_max=None)
        if held is None:
            return s.fail(why)

    # Phase 4: Putting Board B into Board A
    with step(r, 'put') as s:
        # Board B is lowered vertically into the slot of Board A.
        # compliant=True allows the board to align itself via the lead-in.
        # relax=True ensures the robot stops pushing once the board is seated.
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
        # Ensure the assembly is at the target location.
        res = check_in(r, 'board', dest)
        if not res['ok']:
            s.note(offset=res.get('offset_mm'))
        else:
            s.note(ok=True)

    return None

