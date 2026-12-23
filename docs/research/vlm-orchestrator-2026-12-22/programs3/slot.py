"""Slot assembly on library v3.2: the gate program (PLAN.md, milestone 3). Task decisions only: which board has the
slot (the widest gap seen in a top edge), the boards' thickness (task description), and from the video how high B
is lined up above its seat (in board heights), the descent's shape and duration."""
from lib3 import *

BOARD_T = 0.007                 # board thickness (task description)


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        boards = sc.all('board')
        slotted = [b for b in boards if b.slot is not None and (b.gap or 0) > 0.006]
        if not slotted or len(boards) < 2:
            return s.fail('perception', n_boards=len(boards))
        A = max(slotted, key=lambda b: b.gap)
        B = max([b for b in boards if b is not A], key=lambda b: b.n)
    H = 0.5 * (A.top + B.top)
    prof = sk['descent_profile']
    sp = place_in_slot(A, B, thickness=BOARD_T, align=sk['align_height_over_board_width'] * H,
                       profile=(prof['s'], prof['h_over_h0']), T=sk['descent_s'] * TIME_SCALE)
    with step(r, 'pick B') as s:
        held, why = pick_for(r, B, sp)
        if held is None:
            return s.fail(why)
    with step(r, 'insert') as s:
        why = put(r, held, sp)
        if why:
            return s.fail(why)
    return None
