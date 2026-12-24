"""Feasibility oracle for toybox.py: reads the true poses (run_trials4.py --oracle only, never a model's program)
and uses the kit's actions2 skills: grasp the lid's knob, lift the lid off and set it down on a free spot of the
table; pick the block and put it on the box's floor (the jaws along the box's diagonal, where there is room to
open); grasp the knob again, carry the lid over the box turned to line up with it, correct with the lid's true pose
in the jaws, lower it onto the rim and let go. It only shows that the task is within this arm's and gripper's
reach."""
import numpy as np

from actions2 import *

from sim.toybox import LID_T, OVERHANG, SKIRT_H, WALL, fold90   # the oracle may use the task module's geometry

HOVER = 0.008            # the part's lowest point this far above where it goes before the final descent


def yaw_of(R):
    return float(np.arctan2(R[1, 0], R[0, 0]))


def via_above(r, plan, z=0.085):
    """Come in from above: go first to the pre-grasp's xy at TCP height z (if reachable), so the joint-space move
    from the folded arm does not sweep low over the box."""
    if not plan.ok:
        return
    p = np.r_[plan.above[:2], max(z, plan.above[2])]
    ok, q = r.reach(p, plan.R, plan.q_pre)
    if ok:
        r.move_joints(q, 1.4, jaw=r.jaw(plan.gap_open))


def lid_spot(r, truth, s):
    """A free spot on the table for the lid (its centre; the lid keeps the box's yaw): clear of the box by 1.2 cm or
    more (squares side by side), of the block by 3 cm, the whole lid in view, the knob comfortably in reach. Of the
    candidates, the one nearest 16.5 cm from the base axis."""
    pb, Rb = truth('box')
    pt, _ = truth('toy')
    side = s.B + 2 * OVERHANG
    c = pb[:2]
    Rb2 = Rb[:2, :2]
    best = None
    for a in np.radians(np.arange(0, 360, 10)):
        u = np.array([np.cos(a), np.sin(a)])
        u = u / np.abs(u).max()                       # Chebyshev unit: squares side by side
        for gap in (0.012, 0.025, 0.04):
            p = c + Rb2 @ (u * (side + gap))
            corners = p + (Rb2 @ (np.array([[1, 1], [1, -1], [-1, 1], [-1, -1]]) * side / 2).T).T
            rr = np.linalg.norm(p)
            if not (0.10 < rr < 0.23 and (corners[:, 0] > WORKSPACE[0] + 0.01).all()
                    and (corners[:, 0] < WORKSPACE[1] - 0.01).all() and (corners[:, 1] > WORKSPACE[2] + 0.01).all()
                    and (corners[:, 1] < WORKSPACE[3] - 0.01).all()):
                continue
            if np.linalg.norm(corners, axis=1).min() < 0.08:          # clear of the arm's base
                continue
            if np.linalg.norm(p - pt[:2]) < side / np.sqrt(2) + s.toy + 0.03:
                continue
            cost = abs(rr - 0.165) + 0.5 * gap
            if best is None or cost < best[0]:
                best = (cost, p)
    return None if best is None else best[1]


def grasp_lid(r, truth, s, target, turn, tag):
    """Pick the lid by its knob, checking that its reference point (the plate's underside centre) can reach
    target (turned by turn) from above."""
    def find(attempt):
        pl, Rl = truth('lid')
        k = pl + Rl[:, 2] * LID_T
        return plan_grasp(r, k[:2], 2 * s.knob_r, k[2] + s.knob_h, floor=k[2], ref=pl,
                          later=[pose(np.r_[pl[:2], pl[2] + 0.03], tol=0.006),
                                 pose(target + [0, 0, HOVER + 0.01], turn), pose(target, turn)],
                          first_ok=False, flip=attempt % 2 == 1)
    plan = find(0)
    via_above(r, plan)
    return pick(r, find, retries=2, tag=tag, lift=0.008)


def lid_off(r, truth, s):
    with step(r, 'lid off') as sp:
        spot = lid_spot(r, truth, s)
        if spot is None:
            return sp.fail('unreachable')
        target = np.r_[spot, SKIRT_H + 0.002]
        held, why = grasp_lid(r, truth, s, target, 0.0, 'lid')
        if held is None:
            return sp.fail(why)
        pb, _ = truth('box')
        clear = [(pb[:2], (s.B / 2 + OVERHANG) * np.sqrt(2) * 2 + 0.01, s.Hb)]
        carry(r, held, target + [0, 0, HOVER], clear=clear, margin=SKIRT_H + 0.006)
        lower(r, held, target, speed=0.02)
        r.hold(0.2)
        let_go(r, held, relax=True, open_to=2 * s.knob_r + 0.02, up=0.04, home=False)   # no need to look again
        sp.note(spot=np.round(spot, 3))
    return None


def toy_in(r, truth, s):
    with step(r, 'pick block') as sp:
        st = {}

        def find(attempt):
            pt, Rt = truth('toy')
            pb, Rb = truth('box')
            target = np.r_[pb[:2], pb[2] + WALL + 0.001]
            yb, yt = yaw_of(Rb), yaw_of(Rt)
            best = None
            for k in range(4):
                a = yt + k * np.pi / 2 + (np.pi if attempt % 2 else 0.0)
                turn = float(fold90(yb + np.pi / 4 - a))           # jaws along a diagonal of the box at the release
                p = plan_grasp(r, pt[:2], s.toy, pt[2] + s.toy, floor=pt[2], ref=pt, az=[a],
                               later=[pose(target + [0, 0, s.Hb + 0.01], turn), pose(target, turn)])
                if best is None or p.cost < best[0].cost:
                    best = (p, turn)
            st.update(target=target, turn=best[1])
            via_above(r, best[0])
            return best[0]

        held, why = pick(r, find, retries=2, tag='toy', set_down=0.002)
        if held is None:
            return sp.fail(why)
    with step(r, 'block into box') as sp:
        target, turn = st['target'], st['turn']
        pb, _ = truth('box')
        carry(r, held, target + [0, 0, s.Hb + HOVER], turn=turn, clear=[(pb[:2], s.B, s.Hb)], margin=0.012)
        if not check_holding(r, held)['ok']:
            return sp.fail('dropped')
        lower(r, held, target, speed=0.03)
        r.hold(0.2)
        let_go(r, held, open_to=s.toy + 0.012, up=s.Hb + 0.01, home=False)
    return None


def lid_on(r, truth, s, extra_turn=0.0):
    """extra_turn (rad): put the lid down turned this far from lined up (for scorer checks only)."""
    with step(r, 'lid on') as sp:
        pb, Rb = truth('box')
        pl, Rl = truth('lid')
        target = np.r_[pb[:2], pb[2] + s.Hb + 0.0008]
        turn = float(fold90(yaw_of(Rb) - yaw_of(Rl))) + extra_turn
        held, why = grasp_lid(r, truth, s, target, turn, 'lid2')
        if held is None:
            return sp.fail(why)
        clear = [(pb[:2], (s.B / 2 + OVERHANG) * np.sqrt(2) * 2 + 0.01, s.Hb)]
        carry(r, held, target + [0, 0, SKIRT_H + HOVER], turn=turn, clear=clear, margin=SKIRT_H + 0.006)
        if not check_holding(r, held)['ok']:
            return sp.fail('dropped')
        r.hold(0.3)
        for _ in range(1):                    # correct with the lid's true pose in the jaws (the oracle's privilege)
            pl, Rl = truth('lid')
            pb, Rb = truth('box')
            err = pl[:2] - held.where(r)[:2]
            dturn = float(fold90(yaw_of(Rb) - yaw_of(Rl) + extra_turn))
            move_object(r, held, np.r_[pb[:2] - err, target[2] + SKIRT_H + HOVER], turn=held.turn + dturn, T=0.6)
            r.hold(0.3)
        sp.note(err_mm=np.round(err * 1000, 1), dturn_deg=round(np.degrees(dturn), 1))
        lower(r, held, np.r_[pb[:2] - err, target[2]], speed=0.02)
        r.hold(0.3)
        let_go(r, held, relax=True, open_to=2 * s.knob_r + 0.02, up=0.03)
    return None


def run(r, sk, truth=None, scene=None):
    s = scene
    return lid_off(r, truth, s) or toy_in(r, truth, s) or lid_on(r, truth, s)
