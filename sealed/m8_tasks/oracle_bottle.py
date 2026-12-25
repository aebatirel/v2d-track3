"""Feasibility oracle for bottle.py: reads the true poses (run_trials4.py --oracle only, never a model's program). It
uses the kit's actions2 skills to take the cube off the coaster and to pick the lying bottle across its body, then
turns the gripper so that the neck points away from the base, pitches the wrist by 90 deg (tilt_pose: the gripper
from pointing down to pointing outwards) on the way to the coaster, lowers the standing bottle onto it, opens the
jaws and goes straight up. It only shows that the task is within this arm's and gripper's
reach."""
import numpy as np

from actions2 import *

GRIP_AT = 0.74           # where along the body (from the foot) the bottle is gripped
CARRY_Z = 0.075          # the gripped point this high while it is turned
HOVER = 0.012            # the foot this far above the coaster before the final descent
SEAT = 0.0008            # ... and this far when the jaws open


def bottle_state(truth, s):
    p, R = truth('bottle')
    ax = R[:, 2]
    return p, ax, p + ax * GRIP_AT * s.body_l


def via_above(r, plan, z=0.075):
    if not plan.ok:
        return
    p = np.r_[plan.above[:2], max(z, plan.above[2])]
    ok, q = r.reach(p, plan.R, plan.q_pre, loose=True)
    if ok:
        r.move_joints(q, 1.3, jaw=r.jaw(plan.gap_open))


def cube_spot(truth, s):
    """A free spot on the table for the cube: 12-20 cm from the base axis, clear of the coaster, of the lying bottle
    and of the way between them."""
    foot, mouth = s.ends()
    seg = np.linspace(foot, mouth, 12)
    co = np.asarray(s.coaster_xy)
    best = None
    for rr in (0.15, 0.17, 0.19, 0.21):
        for a in np.radians(np.arange(-75, 61, 5)):
            p = rr * np.array([np.cos(a), np.sin(a)])
            if not (WORKSPACE[0] + 0.02 < p[0] and WORKSPACE[2] + 0.03 < p[1] < WORKSPACE[3] - 0.03):
                continue
            d1, d2 = np.linalg.norm(seg - p, axis=1).min(), np.linalg.norm(co - p)
            daz = abs(np.degrees(wrap(a - np.arctan2(co[1], co[0]))))
            if d1 < 0.065 or d2 < s.coaster_r + 0.06 or daz < 28:
                continue
            cost = d2 + abs(rr - 0.17)
            if best is None or cost < best[0]:
                best = (cost, p)
    return None if best is None else best[1]


def clear_cube(r, truth, s):
    with step(r, 'clear coaster') as sp:
        spot = cube_spot(truth, s)
        if spot is None:
            return sp.fail('unreachable')

        def find(attempt):
            pc, Rc = truth('cube')
            a = float(np.arctan2(Rc[1, 0], Rc[0, 0]))
            goal = np.r_[spot, 0.001]
            best = None
            for k in range(4):
                p = plan_grasp(r, pc[:2], s.cube, pc[2] + s.cube, floor=pc[2], ref=pc, az=[a + k * np.pi / 2],
                               later=[pose(goal, loose=True)])
                if best is None or p.cost < best.cost:
                    best = p
            via_above(r, best)
            return best

        held, why = pick(r, find, retries=2, tag='cube')
        if held is None:
            return sp.fail(why)
        now = held.where(r)
        move_object(r, held, np.r_[now[:2], 0.05], T=0.7, w_rot=0.08)
        move_object(r, held, np.r_[spot, 0.05], speed=0.10, w_rot=0.08)
        move_object(r, held, np.r_[spot, 0.001], T=0.8, w_rot=0.08)
        let_go(r, held, up=0.05, home=False)
    return None


def max_pitch(r, g1, local, side, psi, drop):
    """The largest pitch (rad, 72-90 deg) with which the arm holds the gripped point at g1 and `drop` lower."""
    q = r.q
    for deg in np.arange(0, 91, 3):                                  # by continuation, higher up first
        tcp, R, _ = tilt_pose(g1 + [0, 0, 0.03], np.radians(deg), local, side, psi)
        q, _, _ = r.ik(tcp, R, q, iters=100)
    for deg in np.arange(90, 71, -1.5):
        ok, qq = True, q
        for p in (g1 + [0, 0, 0.03], g1, g1 - [0, 0, drop]):
            tcp, R, _ = tilt_pose(p, np.radians(deg), local, side, psi)
            qq, ep, er = r.ik(tcp, R, qq, iters=150)
            ok &= ep < 0.0015 and er < 0.03
        if ok:
            break
    return np.radians(deg)


def stand_bottle(r, truth, s, flip=False, offset=(0.0, 0.0), theta1=None, let_down=0.0):
    """flip (neck towards the base, so it ends upside down), offset (m, xy), theta1 and let_down (m, released this
    much higher): for scorer checks only."""
    co = np.r_[np.asarray(s.coaster_xy) + offset, s.coaster_h]
    psi_c = float(np.arctan2(co[1], co[0]))
    st = {}

    def find(attempt):
        p, ax, g = bottle_state(truth, s)
        beta = float(np.arctan2(ax[1], ax[0])) + (np.pi if flip else 0.0)
        psi_g = float(np.arctan2(g[1], g[0]))
        best = None
        for side in ((1, -1) if attempt % 2 == 0 else (-1, 1)):
            az = beta + side * np.pi / 2
            turn = float(wrap(psi_g - beta))                         # the neck to point outwards, over the grasp
            for t in (turn, turn - 2 * np.pi * np.sign(turn)):
                q = plan_grasp(r, g[:2], 2 * s.body_r, 2 * s.body_r, ref=g, az=[az],
                               later=[pose(np.r_[g[:2], CARRY_Z], t, loose=True)])
                roll = max(abs(q.q_at[4]), abs(q.later_q[0][4]))
                # the wrist roll must get there the way the turn goes, not through its end stop
                through_stop = abs(abs(q.later_q[0][4] - q.q_at[4]) - abs(t)) > 0.5
                cost = (0 if q.ok else 10) + (5 if through_stop else 0) + roll
                if best is None or cost < best[0]:
                    best = (cost, q, side, t)
        _, plan, side, t = best
        st.update(side=side, turn=t, psi=psi_g)
        via_above(r, plan)
        return plan

    with step(r, 'pick bottle') as sp:
        held, why = pick(r, find, retries=2, tag='bottle', set_down=0.002)
        if held is None:
            return sp.fail(why)
        sp.note(side=st['side'], turn_deg=round(np.degrees(st['turn'])))
    with step(r, 'stand it up') as sp:
        side = st['side']
        now = held.where(r)
        move_object(r, held, np.r_[now[:2], CARRY_Z], T=0.8, w_rot=0.08)
        move_object(r, held, np.r_[now[:2], CARRY_Z], turn=st['turn'], w_rot=0.08)
        if not check_holding(r, held)['ok']:
            return sp.fail('dropped')
        local = held.ref_local.copy()                                # the gripped point of the bottle's axis
        g0 = held.where(r)
        up = GRIP_AT * s.body_l if not flip else (1 - GRIP_AT) * s.body_l + s.neck_l
        g1 = co + [0, 0, up + HOVER]
        psi0, dpsi = st['psi'], wrap(psi_c - st['psi'])
        rad0, rad1 = np.linalg.norm(g0[:2]), np.linalg.norm(g1[:2])
        if theta1 is None:                                           # the largest pitch the arm reaches there, up to 90 deg
            theta1 = max_pitch(r, g1, local, side, psi_c, HOVER)
            sp.note(pitch_deg=round(np.degrees(theta1), 1))

        def pose_u(u):                                               # round the base (radius, azimuth), pitching
            w = min_jerk(u)
            a, rr = psi0 + w * dpsi, rad0 + w * (rad1 - rad0)
            at = np.array([rr * np.cos(a), rr * np.sin(a), g0[2] + w * (g1[2] - g0[2]) + 0.02 * np.sin(np.pi * w)])
            tcp, R, _ = tilt_pose(at, w * theta1, local, side, a)
            return tcp, R

        _, worst = r.follow(lambda u: pose_u(u)[0], lambda u: pose_u(u)[1], max(3.0, abs(dpsi) / np.radians(35)))
        r.hold(0.3)
        p, ax, g = bottle_state(truth, s)
        sp.note(worst_mm=round(worst * 1000, 1), tilt_deg=round(np.degrees(np.arccos(np.clip(abs(ax[2]), 0, 1))), 1))
        # correct with the bottle's true place in the jaws (the oracle's privilege), then down
        foot = p if not flip else p + ax * s.length
        _, R = r.fk(r.q)
        err = foot - (co + [0, 0, HOVER])
        r.move_line(r.tcp() - np.r_[err[:2], 0], R, 0.5)
        r.hold(0.2)
        foot_z = (truth('bottle')[0] + (truth('bottle')[1][:, 2] * s.length if flip else 0))[2]
        r.move_line(r.tcp() - [0, 0, foot_z - co[2] - SEAT - let_down], R, 1.0)
        r.hold(0.3)
        r.open(2 * s.body_r + 0.018, 0.4)
        r.hold(0.2)
        r.move_line(r.tcp() - np.r_[R[:2, 0] * 0.004, 0], R, 0.3)
        r.move_line(r.tcp() + [0, 0, s.length * 0.7 + 0.02], R, 1.4, w_rot=0.08)       # up, the jaws either side of it
    return None


def run(r, sk, truth=None, scene=None):
    s = scene
    fail = clear_cube(r, truth, s) or stand_bottle(r, truth, s)
    r.home()
    return fail
