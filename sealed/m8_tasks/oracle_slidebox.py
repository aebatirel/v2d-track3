"""Feasibility oracle for slidebox.py: reads the true poses (run_trials4.py --oracle only, never a model's program)
and uses the kit's actions2 skills: grasp the lid's knob, slide the lid open (short of its end stop), let go; pick
the block out of the box, stand it on the pedestal; grasp the knob again and slide the lid closed. It only shows
that the task is within this arm's and gripper's reach."""
import numpy as np

from actions2 import *

from sim.slidebox import KNOB_IN, LID_T        # the oracle may use the task module's geometry

STOP_SHORT = 0.002       # stop the lid this far before its end stop when opening
CLOSE_TO = 0.0005        # push the lid to this opening (m)
HOVER = 0.008            # the block this far above the pedestal before the final descent


def yaw_of(R):
    return float(np.arctan2(R[1, 0], R[0, 0]))


def via_above(r, plan, z=0.085):
    """Come in from above: first to the pre-grasp's xy at TCP height z, so that the joint-space move from the
    folded arm (or from the last release) does not sweep low over the parts."""
    if not plan.ok:
        return
    p = np.r_[plan.above[:2], max(z, plan.above[2])]
    ok, q = r.reach(p, plan.R, plan.q_pre, loose=True)
    if ok:
        r.move_joints(q, 1.3, jaw=r.jaw(plan.gap_open))


def lid_q(truth):
    pb, Rb = truth('box')
    pl, _ = truth('lid')
    return float(Rb[:, 0] @ (pl - pb))


def slide_lid(r, truth, s, q_to, tag):
    """Grasp the knob and slide the lid to opening q_to; let go and go up."""
    def find(attempt):
        pl, Rl = truth('lid')
        k = pl + Rl @ np.array([s.L / 2 - KNOB_IN, 0.0, LID_T])
        dq = q_to - lid_q(truth)
        plan = plan_grasp(r, k[:2], 2 * s.knob_r, k[2] + s.knob_h, floor=k[2], ref=k,
                          later=[pose(k + Rl[:, 0] * dq, loose=True)], first_ok=False, flip=attempt % 2 == 1)
        via_above(r, plan)
        return plan

    with step(r, tag) as sp:
        held, why = pick(r, find, retries=2, tag=tag, lift=0.0, track_max=None)
        if held is None:
            return sp.fail(why)
        _, Rl = truth('lid')
        move_object(r, held, held.where(r) + Rl[:, 0] * (q_to - lid_q(truth)), speed=0.05, w_rot=0.08)
        r.hold(0.2)
        sp.note(q_after_mm=round(lid_q(truth) * 1000, 1))
        let_go(r, held, relax=True, open_to=2 * s.knob_r + 0.015, up=0.03, home=False)
    return None


def move_block(r, truth, s, offset=(0.0, 0.0)):
    """Pick the block out of the box and stand it on the pedestal. offset (m, xy): for scorer checks only."""
    st = {}

    def find(attempt):
        pk, Rk = truth('block')
        pp, Rp = truth('pedestal')
        pb, _ = truth('box')
        goal = pp + Rp[:, 2] * s.ped_h + np.r_[offset, 0.001]
        a = yaw_of(Rk)
        best = None
        for k in range(4):                     # the closing axis along either side of the block, either way round
            az = a + k * np.pi / 2
            p = plan_grasp(r, pk[:2], s.block_w, pk[2] + s.block_h, floor=pk[2], ref=pk, az=[az], open_extra=0.008,
                           later=[pose(pk + [0, 0, 0.055], loose=True, tol=0.006), pose(goal + [0, 0, HOVER], loose=True),
                                  pose(goal, loose=True)])
            c = np.array([np.cos(az), np.sin(az)])
            p.cost += 5 * max(0.0, c @ (pk[:2] - pb[:2]) / 0.05)       # the moving jaw towards the box's middle
            if best is None or p.cost < best.cost:
                best = p
        st.update(goal=goal)
        via_above(r, best)
        return best

    with step(r, 'pick block') as sp:
        held, why = pick(r, find, retries=2, tag='block', set_down=0.002)
        if held is None:
            return sp.fail(why)
    with step(r, 'onto pedestal') as sp:
        goal = st['goal']
        now = held.where(r)
        z_up = max(s.H + LID_T, s.ped_h) + 0.012
        move_object(r, held, np.r_[now[:2], z_up], T=0.9, w_rot=0.08)
        move_object(r, held, np.r_[goal[:2], z_up], w_rot=0.08)
        if not check_holding(r, held)['ok']:
            return sp.fail('dropped')
        r.hold(0.2)
        pk, _ = truth('block')
        err = pk[:2] - held.where(r)[:2]                  # the block's true place in the jaws (the oracle's privilege)
        move_object(r, held, np.r_[goal[:2] - err, goal[2]], T=1.2, w_rot=0.08)
        r.hold(0.2)
        let_go(r, held, relax=True, open_to=s.block_w + 0.015, up=0.04, home=False)
    return None


def run(r, sk, truth=None, scene=None):
    s = scene
    fail = (slide_lid(r, truth, s, s.travel - STOP_SHORT, 'open') or move_block(r, truth, s)
            or slide_lid(r, truth, s, CLOSE_TO, 'close'))
    r.home()
    return fail
