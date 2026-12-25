"""Feasibility oracle for chest.py: reads the true poses (run_trials4.py --oracle only, never a model's program). It
uses the kit's actions2 skills for the grasps and for the cube; the swing of the lid is built from the robot's
follow(): the held ball knob is led along its circle about the hinge line, the gripper staying close to vertical
(it leans outwards a little as it gets higher, for reach) while the ball turns between the pads. Open to 78 deg, put
the cube in, reach over the lid with closed fingertips and push it shut along the arc. It only shows that the task is
within this arm's and gripper's reach."""
import numpy as np

from actions2 import *

from sim.chest import LID_T, WALL, lid_angle        # the oracle may use the task module's geometry

OPEN_TO = np.radians(78.0)
LEAN = np.radians(14.0)          # the gripper's lean at OPEN_TO (its fingertips outwards)
RHO = 0.045                      # the lid is pushed shut this far from the hinge line


def yaw_of(R):
    return float(np.arctan2(R[1, 0], R[0, 0]))


def ball_at(truth, s, phi):
    """World position of the ball's centre with the lid open by phi."""
    pc, Rc = truth('chest')
    hinge = np.array([s.D, 0.0, s.H])
    k = s.knob_local()
    c, sn = np.cos(phi), np.sin(phi)
    return pc + Rc @ (hinge + np.array([k[0] * c + k[2] * sn, k[1], -k[0] * sn + k[2] * c]))


def lean(phi):
    return LEAN * max(0.0, phi) / OPEN_TO


def grasp_pose(truth, s, phi, side, up=0.0, back=0.0, local=None):
    """(TCP, R) with the ball at `local` in the gripper frame, `up` m further along the gripper's axis (away from the
    fingertips) and the fixed pad `back` m further off the ball."""
    loc = np.array([s.ball_r, 0.0, -0.0045]) if local is None else np.asarray(local, float)
    tcp, R, _ = tilt_pose(ball_at(truth, s, phi), lean(phi), loc + np.array([back, 0.0, -up]), side)
    return tcp, R


def solve(r, tcp, R, q0):
    q, ep, er = r.ik(tcp, R, q0, iters=200, w_rot=0.25)
    return q, ep < 0.004 and er < 0.15


def grasp_knob(r, truth, s, tag):
    """Pinch the ball at the lid's present angle, the jaws closing along the hinge line. Returns (side, local) or None."""
    for side in (1, -1):
        phi = lid_angle(truth)
        clear, gap_open = 0.006, 2 * s.ball_r + 0.018
        ok = True
        q = r.seed(ball_at(truth, s, phi))
        q[4] = side * np.pi / 2
        poses = [grasp_pose(truth, s, phi, side, back=clear), grasp_pose(truth, s, phi, side, up=0.032, back=clear)]
        qs = []
        for tcp, R in poses:
            q, good = solve(r, tcp, R, q)
            ok &= good
            qs.append(q)
        if ok:
            break
    r.log(tag + '_plan', side=side, ok=bool(ok), phi_deg=round(np.degrees(phi), 1))
    if not ok:
        return None
    r.move_joints(qs[1], 1.4, jaw=r.jaw(gap_open))
    r.move_line(*poses[0], 0.9)
    closed, R = grasp_pose(truth, s, phi, side)
    p0, j0, j1 = r.tcp(), r.jaw(gap_open), r.jaw(2 * s.ball_r - SQUEEZE)
    r.follow(lambda u: p0 + min_jerk(u) * (closed - p0), lambda u: R, 0.5, jaw_fn=lambda u: j0 + min_jerk(u) * (j1 - j0))
    r.hold(0.3)
    gap = r.gap()
    held = gap > 2 * s.ball_r - SQUEEZE + 0.0015
    r.log(tag, held=bool(held), gap_mm=round(gap * 1000, 1))
    if not held:
        r.open(gap_open)
        r.lift(0.03, R, 0.6, w_rot=0.08)
        return None
    _, R0 = r.fk(r.q)                                        # the ball's true place in the jaws (the oracle's privilege)
    return side, R0.T @ (ball_at(truth, s, lid_angle(truth)) - r.tcp_measured())


def swing(r, truth, s, phi1, tag):
    """Grasp the knob and swing the lid to phi1; let go and go up along the gripper's axis."""
    with step(r, tag) as sp:
        g = grasp_knob(r, truth, s, tag) or grasp_knob(r, truth, s, tag + '2')
        if g is None:
            return sp.fail('grasp_miss')
        side, local = g
        phi0 = lid_angle(truth)
        w = lambda u: phi0 + min_jerk(u) * (phi1 - phi0)
        pose_u = lambda u: grasp_pose(truth, s, w(u), side, local=local)
        T = max(1.5, abs(phi1 - phi0) / np.radians(28))
        _, worst = r.follow(lambda u: pose_u(u)[0], lambda u: pose_u(u)[1], T, w_rot=0.15)
        r.hold(0.2)
        sp.note(lid_deg=round(np.degrees(lid_angle(truth)), 1), worst_mm=round(worst * 1000, 1))
        r.open(2 * s.ball_r + 0.014)
        r.hold(0.1)
        _, R = r.fk(r.q)
        r.move_line(r.tcp() - R[:, 0] * 0.004, R, 0.3, w_rot=0.08)
        r.move_line(r.tcp() + R[:, 2] * 0.03, R, 0.7, w_rot=0.08)
        sp.note(lid_after_deg=round(np.degrees(lid_angle(truth)), 1))
    return None


def block_in(r, truth, s, local=None):
    """local: put the cube down with its underside's middle at this point of the chest's frame instead (for scorer
    checks only)."""
    st = {}

    def find(attempt):
        pb, Rb = truth('block')
        pc, Rc = truth('chest')
        goal = pc + Rc @ (np.array([s.D * 0.46, 0.0, WALL + 0.001]) if local is None else np.asarray(local, float))
        across = yaw_of(Rc) + np.pi / 2                              # at the release: the jaws along the hinge line
        best = None
        for k in range(4):
            a = yaw_of(Rb) + k * np.pi / 2
            for t in (across - a, across - a + np.pi):
                t = float(wrap(t))
                p = plan_grasp(r, pb[:2], s.block, pb[2] + s.block, floor=pb[2], ref=pb, az=[a],
                               later=[pose(np.r_[goal[:2], max(s.H, goal[2]) + 0.012], t, loose=True), pose(goal, t, loose=True)])
                p.cost += 0.3 * abs(t)
                if best is None or p.cost < best[0].cost:
                    best = (p, t)
        st.update(goal=goal, turn=best[1])
        if best[0].ok:
            ok, q = r.reach(np.r_[best[0].above[:2], 0.085], best[0].R, best[0].q_pre, loose=True)
            if ok:
                r.move_joints(q, 1.3, jaw=r.jaw(best[0].gap_open))
        return best[0]

    with step(r, 'pick cube') as sp:
        held, why = pick(r, find, retries=2, tag='cube', set_down=0.002)
        if held is None:
            return sp.fail(why)
    with step(r, 'cube into chest') as sp:
        goal, turn = st['goal'], st['turn']
        now, z_up = held.where(r), max(s.H, goal[2]) + 0.012
        move_object(r, held, np.r_[now[:2], z_up], T=0.8, w_rot=0.08)
        move_object(r, held, np.r_[goal[:2], z_up], turn=turn, w_rot=0.08)
        if not check_holding(r, held)['ok']:
            return sp.fail('dropped')
        move_object(r, held, goal, T=1.0, w_rot=0.08)
        r.hold(0.2)
        r.open(s.block + 0.014)
        r.hold(0.2)
        r.move_line(r.tcp() + [0, 0, s.H + 0.02], held.R(), 0.9, w_rot=0.08)
        sp.note(lid_deg=round(np.degrees(lid_angle(truth)), 1))
    return None


def tip_pose(truth, s, phi, lateral, theta, side, off=0.0):
    """(TCP, R): the closed fingertips' lower corner on the base's side at the lid's outer face, RHO from the hinge
    line, for a lid open by phi; lateral: along the hinge line (beside the knob); off: this far off the face."""
    pc, Rc = truth('chest')
    c, sn = np.cos(phi), np.sin(phi)
    n = LID_T + off
    at = pc + Rc @ np.array([s.D - RHO * c + n * sn, lateral, s.H + RHO * sn + n * c])
    tcp, R, _ = tilt_pose(at, theta, np.array([0.002, side * 0.008, -PAD_HALF_H]), side)
    return tcp, R


def push_shut(r, truth, s, phi1=np.radians(-3.0)):
    """The closed fingertips over the open lid, down behind it beside the knob, then along the arc about the hinge
    line, pushing the lid shut in front of them."""
    with step(r, 'shut') as sp:
        phi0 = lid_angle(truth)
        th = lambda phi: np.radians(22.0) * np.clip(phi / np.radians(80), 0, 1)
        best = None
        for lateral in (0.027, -0.027):
            for side in (1, -1):
                q = r.seed(ball_at(truth, s, phi0))
                q[4] = side * np.pi / 2
                qs, ok = [], True
                for phi, off in ((phi0, 0.012), (0.5 * phi0, 0.0), (0.0, 0.0)):
                    tcp, R = tip_pose(truth, s, phi, lateral, th(phi), side, off)
                    q, good = solve(r, tcp, R, q)
                    ok &= good
                    qs.append(q)
                if ok and (best is None or abs(qs[0][4]) < abs(best[2][4])):
                    best = (lateral, side, qs[0])
        if best is None:
            return sp.fail('unreachable')
        lateral, side, q0 = best
        behind, R = tip_pose(truth, s, phi0, lateral, th(phi0), side, 0.012)
        over = behind + R[:, 2] * 0.045
        q_over, _, _ = r.ik(over, R, q0, w_rot=0.08)
        high = r.tcp() + [0, 0, 0.0]
        r.move_joints(np.r_[r.q[:5]], 0.3, jaw=r.jaw(0.0))
        r.move_line(np.r_[high[:2], max(high[2], over[2])], R, 0.7, w_rot=0.03)       # up on this side of the lid
        r.move_joints(q_over, 1.0)
        r.move_line(behind, R, 0.8, w_rot=0.15)
        w = lambda u: phi0 + min_jerk(u) * (phi1 - phi0)
        off = lambda u: 0.012 * (1 - min(1.0, u / 0.15))
        pose_u = lambda u: tip_pose(truth, s, w(u), lateral, th(w(u)), side, off(u))
        _, worst = r.follow(lambda u: pose_u(u)[0], lambda u: pose_u(u)[1], 3.5, w_rot=0.15)
        r.hold(0.2)
        sp.note(lid_deg=round(np.degrees(lid_angle(truth)), 1), worst_mm=round(worst * 1000, 1))
        r.lift(0.04, r.fk(r.q)[1], 0.8, w_rot=0.08)
    return None


def run(r, sk, truth=None, scene=None):
    s = scene
    fail = swing(r, truth, s, OPEN_TO, 'open') or block_in(r, truth, s) or push_shut(r, truth, s)
    r.home()
    return fail
