"""Feasibility oracle for tower.py: reads the blocks' true poses (run_trials4.py --oracle only, never a model's
program) and stacks them with the kit's actions2 skills: the middle block onto the widest, then the narrowest onto
the middle one, each centred on the block below. It only shows that the task is within this arm's and gripper's
reach."""
import numpy as np

from actions2 import *

LIFT_OVER = 0.010        # the carried block's bottom this far above everything it passes over
HOVER = 0.008            # ... and this far above the block below before the final descent
SEAT = 0.001             # the final descent ends this far above the block below


def pose_of(truth, i, b):
    """Bottom centre, yaw and top height of block i (true pose)."""
    P, R = truth(f'block{i}')
    return P, float(np.arctan2(R[1, 0], R[0, 0])), float(P[2] + R[2, 2] * b.h)


def via_above(r, plan, z=0.088):
    """Come in from above: the joint-space move from the folded arm to a pre-grasp pose swept low over the
    tower; go first to the pre-grasp's xy at TCP height z (if reachable)."""
    if not plan.ok:
        return
    p = np.r_[plan.above[:2], max(z, plan.above[2])]
    ok, q = r.reach(p, plan.R, plan.q_pre)
    if ok:
        r.move_joints(q, 1.4, jaw=r.jaw(plan.gap_open))


def stack_on(r, truth, s, iu, il, offset=(0.0, 0.0), tag=''):
    """Pick block iu and put it on block il, its centre `offset` (xy, m) from il's centre. Returns a failure label
    or None."""
    bu, bl = s.blocks[iu], s.blocks[il]
    st = {}

    def find(attempt):
        Pu, yu, top_u = pose_of(truth, iu, bu)
        Pl, yl, top_l = pose_of(truth, il, bl)
        target = np.r_[Pl[:2] + np.asarray(offset), top_l + SEAT]
        st.update(target=target)
        az = [yu + k * np.pi / 2 for k in range(4)]          # jaws square to a pair of faces
        plan = plan_grasp(r, Pu[:2], bu.w, top_u, floor=Pu[2], ref=Pu, az=az,
                          later=[pose(target + [0, 0, HOVER + 0.01]), pose(target)], first_ok=False)
        via_above(r, plan)
        return plan

    with step(r, f'pick block {tag}') as sp:
        held, why = pick(r, find, retries=2, set_down=0.002)
        if held is None:
            return sp.fail(why)
    with step(r, f'stack block {tag}') as sp:
        target = st['target']
        clear = []
        for j, b in enumerate(s.blocks):
            if j != iu:
                P, _, top = pose_of(truth, j, b)
                clear.append((P[:2], b.w * 0.75 + bu.w * 0.75 + 0.01, top))
        carry(r, held, target + [0, 0, HOVER], clear=clear, margin=LIFT_OVER)
        if not check_holding(r, held)['ok']:
            return sp.fail('dropped')
        lower(r, held, target, speed=0.02)
        r.hold(0.3)
        let_go(r, held, up=0.03, home=False)
        # back away towards the base before folding: the fold's joint-space path swept low over the tower
        p = r.tcp()
        r.move_line(p - np.r_[radial(p[:2]) * 0.06, 0.0] + [0, 0, 0.005], held.R(), 0.8, w_rot=0.08)
        r.home()
    return None


def run(r, sk, truth=None, scene=None):
    s = scene
    idx = {b.rank: i for i, b in enumerate(s.blocks)}
    for upper in (1, 2):                       # the middle block onto the widest, the narrowest onto the middle
        fail = stack_on(r, truth, s, idx[upper], idx[upper - 1], tag=str(upper))
        if fail:
            return fail
    return None
