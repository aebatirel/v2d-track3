"""Bottle on a coaster on library v6.1, written after the 24 model sessions (PLAN.md, milestone 8).
The coaster with the cube is seen as one `lid` with a knob, the bottle as one block or as two (body, neck), so the program
reads the cube's sides and the bottle's axis, radius and foot from the parts' points itself. `reorient` only turns about the
arm's own sideways axis and wants the whole turn reachable where it is asked: here the grasp is searched (plan_grasp with a
`check`) so that the bottle, its neck pointing away from the base, can be turned up on the way to the coaster and set down
with the hand level. Numbers from the task text: body 2.6-3.2 cm across, 7.0-8.0 cm long, coaster 5.8-6.6 cm across."""
from lib61 import *

GRIP = (0.048, 0.054, 0.042)              # m from the foot: where the jaws hold the body
TILTS = np.radians([90, 87, 84, 81, 78])      # how far the bottle is turned up; let go with a small lean it rocks upright
LAND = 0.0015                             # m above the coaster when let go
OVER = 0.038                              # m: the cube's underside on the way (the bottle is 3.2 cm tall); 5 cm is out of reach over the coaster


def rect(Q):
    """Rectangle of least area round the xy points Q: centre, azimuth of a side's normal, (length, width)."""
    best = None
    for a in np.radians(np.arange(0, 90, 1.0)):
        u, v = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
        lo = np.array([np.percentile(Q @ u, 2), np.percentile(Q @ v, 2)])
        hi = np.array([np.percentile(Q @ u, 98), np.percentile(Q @ v, 98)])
        d, m = hi - lo, (lo + hi) / 2
        if best is None or d[0] * d[1] < best[0]:
            best = (d[0] * d[1], m[0] * u + m[1] * v, a, tuple(sorted(d, reverse=True)))
    return best[1:]


def bottle_at(P):
    """The lying bottle from its points: foot (xy), u (unit xy vector foot -> neck), body radius, body length."""
    c = np.median(P[:, :2], axis=0)
    w, V = np.linalg.eigh(np.cov((P[:, :2] - c).T))
    u = V[:, 1]
    s = (P[:, :2] - c) @ u
    edges = np.arange(np.percentile(s, 0.5), np.percentile(s, 99.5) + 0.003, 0.003)
    tops = np.array([np.percentile(P[(s >= a) & (s < a + 0.003), 2], 95) if ((s >= a) & (s < a + 0.003)).sum() > 5 else np.nan for a in edges])
    high = np.nanpercentile(tops, 75)
    n = len(tops)
    if np.nanmean(tops[:max(n // 6, 2)]) < np.nanmean(tops[-max(n // 6, 2):]):              # the low end is the neck
        u, s, tops, edges = -u, -s, tops[::-1], -(edges[::-1] + 0.003)
    low = [i for i in range(n // 2, n) if tops[i] < high - 0.004]
    s_neck = edges[low[0]] if low else np.percentile(s, 99) - 0.021
    body = P[(s < s_neck - 0.002) & (P[:, 2] > 0.006)]
    # the body's axis: a level line at height rb whose distance to the points is rb
    a, off, rb = float(np.arctan2(u[1], u[0])), 0.0, float(np.clip(high / 2, 0.0125, 0.0165))
    c0 = body[:, :2].mean(0)
    for _ in range(25):
        nrm = np.array([-np.sin(a), np.cos(a)])
        dirn = np.array([np.cos(a), np.sin(a)])
        t, l = (body[:, :2] - c0) @ nrm - off, (body[:, :2] - c0) @ dirn
        h = body[:, 2] - rb
        dist = np.maximum(np.hypot(t, h), 1e-6)
        e = dist - rb
        keep = (np.abs(e) < 0.004) & (h > -0.004)
        J = np.stack([-t / dist * l, -t / dist, -h / dist - 1], 1)[keep]
        J = np.vstack([J, [0, 0, 0.5 * np.sqrt(keep.sum())]])
        step_ = -np.linalg.lstsq(J, np.r_[e[keep], 0.5 * np.sqrt(keep.sum()) * (rb - high / 2)], rcond=None)[0]
        a, off, rb = a + float(np.clip(step_[0], -0.1, 0.1)), off + float(step_[1]), float(np.clip(rb + step_[2], 0.0125, 0.0165))
    dirn, nrm = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
    l = (body[:, :2] - c0) @ dirn
    foot = float(np.percentile(l, 1.0))
    neck_l = float((c + u * s_neck - c0) @ dirn)
    return Rec(foot=c0 + nrm * off + dirn * foot, u=dirn, r=rb, length=neck_l - foot, resid=float(np.median(np.abs(e[keep]))))


class StandUp:
    """The hand's way from above the table to the bottle standing on the coaster: at(u) for the turn, then `end`."""

    def __init__(self, goal, theta, local, side):
        self.theta, self.side = theta, side
        self.end, self.R_end, self.psi = tilt_pose(goal, theta, local, side)
        self.out = np.r_[np.cos(self.psi), np.sin(self.psi), 0.0]
        self.high = self.end + [0, 0, 0.030]
        self.start = np.r_[radial(self.end) * 0.19, 0.082]                                     # an upright hand does not reach above 9 cm

    def at(self, u):
        w = min_jerk(u)
        p, R, _ = tilt_pose(self.start + (self.high - self.start) * w, self.theta * w, np.zeros(3), self.side)
        return p, R

    def misses(self, r, q):
        worst = 0.0
        for p, R in [self.at(u) for u in np.linspace(0, 1, 7)] + [(self.end, self.R_end)]:
            q, ep, er = r.ik(p, R, q)
            worst = max(worst, ep + 0.03 * max(er - 0.05, 0))
        return worst


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        lid = sc.find('lid')
        if lid is None:
            return s.fail('perception', coaster=False)
        co_top = float(lid.knob.base_top)
        cc = np.asarray(lid.box.center if lid.box is not None else outline_circle(lid).center)
        K = lid.P[lid.P[:, 2] > lid.top - 0.006]
        k_xy, k_az, k_size = rect(K[:, :2])
        near = lambda Q, c, d: np.linalg.norm(Q[:, :2] - c, axis=1) < d
        P = np.vstack([p.P for p in sc.parts if p != lid and not near(p.center[None], cc, 0.04)[0]] or [np.zeros((0, 3))])
        if len(P) < 200:
            return s.fail('perception', bottle=len(P))
        b = bottle_at(P)
        s.note(coaster=np.round(cc, 4).tolist(), co_top=round(co_top, 4), cube=np.round(k_xy, 4).tolist(), foot=np.round(b.foot, 4).tolist(),
               yaw=round(float(np.degrees(np.arctan2(b.u[1], b.u[0]))), 1), r_mm=round(b.r * 1000, 1), len_mm=round(b.length * 1000, 1))
    with step(r, 'cube') as s:
        width, top = float(np.clip(np.mean(k_size), 0.020, 0.024)), float(lid.top)
        seg = b.foot + np.linspace(-0.005, 0.105, 23)[:, None] * b.u
        spots = []
        n_ = np.array([-b.u[1], b.u[0]])
        fingers = np.array([b.foot + b.u * g + n_ * k for g in (0.042, 0.048, 0.054) for k in (-0.045, -0.030, 0.030, 0.045)])
        for az in np.radians(np.arange(-100, 101, 5)):
            for rad in (0.13, 0.15, 0.17, 0.19, 0.21, 0.23):
                x = np.array([np.cos(az), np.sin(az)]) * rad
                d_b, d_c = np.linalg.norm(seg - x, axis=1).min(), np.linalg.norm(x - cc)
                lane = 1.0 if x @ cc < 0 else abs(x[0] * cc[1] - x[1] * cc[0]) / np.linalg.norm(cc)                 # from the hand's way to the coaster
                d_f = np.linalg.norm(fingers - x, axis=1).min()
                if d_b > 0.042 and d_f > 0.034 and d_c > 0.062 and lane > 0.042:               # needed room; then as much as there is, up to 1.5 cm more
                    room = min(d_b - 0.042, d_f - 0.034, d_c - 0.062, lane - 0.042, 0.015)
                    on_way = cc + np.linspace(0, 1, 15)[:, None] * (x - cc)
                    crosses = np.linalg.norm(on_way[:, None] - seg[None], axis=2).min() < 0.034
                    spots.append((d_c + 0.3 * abs(rad - 0.18) - 8 * room + 0.2 * crosses, x))
        if not spots:
            return s.fail('unreachable', spot=None)
        spots = [x for _, x in sorted(spots, key=lambda y: y[0])][:14]

        def find(attempt):
            best = None
            for x in spots:
                via = x
                p = plan_grasp(r, k_xy, width, top, floor=co_top, az=k_az + np.pi / 2 * np.arange(4), first_ok=False, clear=0.008,
                               later=[pose(np.r_[k_xy, OVER], loose=True), pose(np.r_[via, OVER], loose=True), pose(np.r_[x, 0.003], loose=True)])
                p.info['spot'] = x
                if best is None or p.cost < best.cost:
                    best = p
                if p.ok:
                    break
            r.log('cube_plan', ok=best.ok, reason=best.reason, spots=len(spots), roll=round(best.roll, 2), at=best.at, spot=best.info['spot'])
            return best

        held, why = pick(r, find, retries=2, tag='cube', set_down=0.002)
        if held is None:
            return s.fail(why)
        x = held.plan.info['spot']
        carry(r, held, np.r_[x, OVER], height=OVER)
        lower(r, held, np.r_[x, 0.003])
        let_go(r, held, up=0.05)
    with step(r, 'see bottle') as s:
        sc = see(r)
        P = np.vstack([p.P for p in sc.parts if not near(p.center[None], cc, 0.04)[0] and not near(p.center[None], x, 0.03)[0]] or [np.zeros((0, 3))])
        if len(P) < 200:
            return s.fail('perception', bottle=len(P))
        b = bottle_at(P)
        disc = sorted((p for p in sc.parts if near(p.center[None], cc, 0.03)[0]), key=lambda p: -p.n)
        if disc:                                                                            # the coaster alone: a better centre
            o = outline_circle(disc[0])
            if o is not None and 0.026 < o.radius < 0.037 and np.linalg.norm(o.center - cc) < 0.01:
                cc = np.asarray(o.center)
        s.note(coaster=np.round(cc, 4).tolist(), foot=np.round(b.foot, 4).tolist(), yaw=round(float(np.degrees(np.arctan2(b.u[1], b.u[0]))), 1),
               r_mm=round(b.r * 1000, 1), len_mm=round(b.length * 1000, 1), resid_mm=round(b.resid * 1000, 2))
    with step(r, 'stand') as s:
        goal = np.r_[cc, co_top + LAND]
        yaw = float(np.arctan2(b.u[1], b.u[0]))

        def find(attempt):
            nonlocal b, yaw
            if attempt:
                Q = [p.P for p in see(r).parts if not near(p.center[None], cc, 0.04)[0] and not near(p.center[None], x, 0.03)[0]]
                if Q:
                    b = bottle_at(np.vstack(Q))
                    yaw = float(np.arctan2(b.u[1], b.u[0]))
            foot = np.r_[b.foot, b.r]
            best = None
            for g in GRIP:
                for f in (1, -1):
                    def stands(plan, side=f):
                        for i, th in enumerate(TILTS):
                            up = StandUp(goal, th, plan.ref_local, side)
                            m = up.misses(r, plan.q_pre)
                            if m < 0.004:
                                return True, 0.3 * i, dict(side=side, theta=float(th), miss_mm=round(m * 1000, 1))
                        return False, 0.0
                    p = plan_grasp(r, b.foot + b.u * g, 2 * b.r, 2 * b.r, ref=foot, az=yaw + f * np.pi / 2, check=stands, clear=0.009, open_extra=0.018)
                    if best is None or p.cost < best.cost:
                        best = p
                if best.ok:
                    break
            return best

        held, why = pick(r, find, retries=2, tag='bottle', set_down=0.002, lift=0.03, track_max=None)
        if held is None:
            return s.fail(why)
        i = held.plan.info
        way = StandUp(goal, i['theta'], held.ref_local, i['side'])
        s.note(theta=round(float(np.degrees(i['theta']))), side=i['side'], psi=round(float(np.degrees(way.psi)), 1), goal=np.round(goal, 4).tolist())
        # up, then across to the start of the turn, the neck swinging round to point away from the base
        p0, az0 = r.tcp(), held.plan.az
        p1, R1 = way.at(0.0)
        az1 = az0 + float(wrap(np.arctan2(R1[1, 0], R1[0, 0]) - az0))
        r.move_line(np.r_[p0[:2], p1[2]], topdown_R(az0), max(0.8, (p1[2] - p0[2]) / 0.08), w_rot=0.08)
        a0, a1 = float(np.arctan2(p0[1], p0[0])), float(np.arctan2(p1[1], p1[0]))
        r0, r1 = float(np.linalg.norm(p0[:2])), float(np.linalg.norm(p1[:2]))
        def across_(u):
            w = min_jerk(u)
            a, d = a0 + (a1 - a0) * w, r0 + (r1 - r0) * w
            return np.r_[d * np.cos(a), d * np.sin(a), p1[2]]
        r.follow(across_, lambda u: topdown_R(az0 + (az1 - az0) * min_jerk(u)), max(1.0, abs(az1 - az0) / 1.2, abs(a1 - a0) / 0.6), w_rot=0.08)
        ok, worst = r.follow(lambda u: way.at(u)[0], lambda u: way.at(u)[1], 2.5)
        if not check_holding(r, held)['ok']:
            return s.fail('dropped')
        r.hold(0.2)
        r.move_line(way.end, way.R_end, 1.6)
        r.hold(0.4)
        s.note(worst_mm=round(worst * 1000, 1), lag_mm=round(r.tracking_error() * 1000, 1))
        c = way.R_end[:, 0]                                                                 # from the fixed finger to the moving jaw
        r.open(2 * b.r + 0.016, 0.6)
        r.hold(0.3)
        r.move_line(way.end - c * 0.006, way.R_end, 0.5)
        back = way.end - c * 0.006 - way.out * 0.065
        r.move_line(back, way.R_end, 1.2)
        q, R = tilt_pose(np.r_[radial(back) * 0.17, 0.11], way.theta * 0.4, np.zeros(3), way.side)[:2]
        r.move_line(q, R, 1.2, w_rot=0.08)
        r.home()
    return None
