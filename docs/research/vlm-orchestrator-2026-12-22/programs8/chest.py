"""Chest with a hinged lid on library v6.1, written after the 24 model sessions (PLAN.md, milestone 8).
No helper swings a lid. `reorient` turns the hand with the part; this lid's knob is a smooth ball that turns between the
jaws (task text), so the hand stays nearly upright and follows the ball's arc round the hinge: r.follow with tilt_pose.
It leans outward a little on the way, because the arm does not reach the arc's far end with an upright hand. The lid is
opened to 70 degrees only: the cube still passes in front of it, and the closed fingers can press it down from above, beside
the ball (gripping the ball a second time failed whenever the lid had been touched). Numbers from the task text: the hinge is the
chest's back top edge, the lid 4 mm thick, the ball's axis 1 cm from the lid's front edge."""
from lib61 import *

LID_T, BALL_IN = 0.004, 0.010
OPEN = np.radians(70)
TILTS = np.radians([0, 4, 8, 12, 16, 20, 25])
SIDE = 0.027                 # m: the closed fingers press this far to the side of the ball (it is 9 mm, they 13 mm to each side)
TIP, HALF = PAD_HALF_H, 0.009  # m: the fingertip's lower edge below the TCP, half its width across the closing direction


class Swing:
    """The ball's arc and the hand on it. h: the hinge (xyz), d: unit xy vector from the front to the back."""

    def __init__(self, ball, hinge, d):
        v = ball - hinge
        self.h, self.d, a, z = hinge, d, float(-(v[:2] @ d)), float(v[2])
        self.rad, self.a0, self.tilt = float(np.hypot(a, z)), float(np.arctan2(z, a)), 0.0
        self.ball = ball

    def at(self, th):
        c = self.a0 + th
        p = np.r_[self.ball[:2] + self.d * self.rad * (np.cos(self.a0) - np.cos(c)), self.h[2] + self.rad * np.sin(c)]
        return p

    def hand(self, th, local, side):
        tcp, R, _ = tilt_pose(self.at(th), self.tilt * max(th, 0.0) / OPEN, local, side)
        return tcp, R

    def reachable(self, r, local, side, q):
        for th in np.linspace(0, OPEN, 9):
            ok, q = r.reach(*self.hand(th, local, side), q)
            if not ok:
                return False
        tcp, R = self.hand(OPEN, local, side)
        return r.reach(tcp + [0, 0, 0.03], R, q)[0]

    def run(self, r, local, side, th0, th1, T):
        f = lambda u: self.hand(th0 + (th1 - th0) * min_jerk(u), local, side)
        return r.follow(lambda u: f(u)[0], lambda u: f(u)[1], T)


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        lid = sc.find('lid')
        cube = sc.find('block', exclude=[lid] if lid is not None else [])
        if lid is None or cube is None or lid.box is None:
            return s.fail('perception', lid=lid is not None, cube=cube is not None)
        k, b = lid.knob, lid.box
        out = radial(b.center)
        d = b.v if abs(b.v @ out) > abs(b.u @ out) else b.u                                 # square to the hinge ...
        d = d if d @ out > 0 else -d                                                        # ... pointing to the back
        depth = float(abs(b.size[0] * (b.u @ d)) + abs(b.size[1] * (b.v @ d)))
        ball = np.r_[k.center, k.base_top + 0.0148]                                         # 6.5 mm + its radius above the lid
        hinge = np.r_[k.center + d * (depth - BALL_IN), k.base_top - LID_T]
        swing = Swing(ball, hinge, d)
        s.note(depth=round(depth, 4), top=round(float(k.base_top), 4), ball=np.round(ball, 4).tolist(), hinge=np.round(hinge, 4).tolist())
    with step(r, 'open') as s:
        psi = float(np.arctan2(ball[1], ball[0]))
        width = float(np.clip(2 * k.radius, 0.015, 0.018))

        def find(attempt):
            plans = []
            for side in (1, -1):
                def swings(plan):
                    for swing.tilt in TILTS:
                        if swing.reachable(r, plan.ref_local, side, plan.q_at):
                            return True, float(swing.tilt), dict(side=side, tilt_=swing.tilt)
                    return False, 0.0
                plans.append(plan_grasp(r, k.center, width, k.top, z=k.base_top + 0.0215, ref=ball, az=psi + side * np.pi / 2,
                                        check=swings, clear=0.009, open_extra=0.016))
            return min(plans, key=lambda p: p.cost)

        held, why = pick(r, find, retries=2, tag='knob', lift=0.0, track_max=None)
        if held is None:
            return s.fail(why)
        side, swing.tilt = held.plan.info['side'], held.plan.info['tilt_']
        local, gap = held.plan.ref_local, held.plan.gap_open
        ok, worst = swing.run(r, local, side, 0.0, OPEN, 3.0)
        s.note(worst_mm=round(worst * 1000, 1), tilt=round(float(np.degrees(swing.tilt))), on_ball_mm=round(r.gap() * 1000, 1))
        there, Rt = swing.hand(OPEN, local, side)
        # off the ball sideways and away from the lid, straight up, jaw shut, back in front of the lid high up, then fold:
        # folding away from above the lid, the open fingers pushed it on to its end stop
        off = there - np.r_[Rt[:2, 0], 0.0] * 0.006
        high = off + [0, 0, 0.045]
        front = np.r_[ball[:2] - d * 0.01, high[2]]
        r.open(gap)
        r.hold(0.2)
        r.move_line(off, Rt, 0.4)
        r.move_line(high, Rt, 0.8, w_rot=0.08)
        r.open(0.02)
        r.move_line(front, topdown_R(held.plan.az), 0.8, w_rot=0.08)
        r.home()
    with step(r, 'cube') as s:
        sc2 = see(r)                                                                        # the lid moved: forget the first look
        c = sc2.get(cube) or cube
        # `put` would carry it over the upright lid (10 cm: out of reach), so: low, level with the opening first, then in
        inside = hinge[:2] - d * (depth - 0.003) * 0.60                                     # a little to the front: the lid stands at the back
        over = float(k.base_top) + 0.012
        via = c.center + d * float((inside - c.center) @ d)
        along = float(np.arctan2(d[0], -d[1]))                                              # the jaws open along the hinge: most room

        def find(attempt):
            now = c if attempt == 0 else (see(r).find('block', near=c.center, within=0.04) or c)
            at, plans = now.center, []
            for a in now.box.yaw + np.pi / 2 * np.arange(4) if now.box is not None else azimuths(at):
                for g in (along, along + np.pi):
                    t = float(wrap(g - a))
                    if abs(t) < np.radians(130):
                        plans.append((plan_grasp(r, at, now.width, now.top, az=float(a), clear=0.010, open_extra=0.018, later=[
                            pose(np.r_[at, over]), pose(np.r_[via, over], t), pose(np.r_[inside, over], t), pose(np.r_[inside, 0.016], t)]), t))
            plan, t = min(plans, key=lambda x: x[0].cost + 0.2 * abs(x[1]))
            plan.info['turn'] = t
            a1, lid_az = float(np.arctan2(at[1], at[0])), float(np.arctan2(hinge[1], hinge[0]))
            if plan.ok and a1 < lid_az:                                                     # the folded arm is on the other side: swing past
                a0 = float(np.arctan2(*r.tcp()[[1, 0]]))                                    # in front of the open lid, not through it
                f = lambda u: a0 + (a1 - a0) * min_jerk(u)
                r.open(0.02)
                r.follow(lambda u: np.r_[radial([np.cos(f(u)), np.sin(f(u))]) * 0.12, 0.14], lambda u: topdown_R(f(u) + np.pi / 2), 1.8, w_rot=0.08)
            return plan

        held, why = pick(r, find, retries=2, tag='cube', set_down=0.002)
        if held is None:
            return s.fail(why)
        t = held.plan.info['turn']
        carry(r, held, np.r_[via, over], turn=t, height=over)
        move_object(r, held, np.r_[inside, over], turn=t)
        if not check_holding(r, held)['ok']:
            return s.fail('dropped')
        lower(r, held, np.r_[inside, 0.016])
        let_go(r, held, open_to=held.plan.width + 0.012, up=0.06, home=False)                # stay: folded, the way to the lid is barred by the base
    with step(r, 'shut') as s:
        L, start = depth - BALL_IN + 0.002, np.radians(84)
        t3 = np.r_[-d[1], d[0], 0.0]

        def press(th, side_, az, lean):
            """The hand whose fingertip edge touches the lid's top face near its front edge, the lid open by th."""
            lean = lean * np.clip(th / start, 0, 1)
            e, n = np.r_[-d * np.cos(th), np.sin(th)], np.r_[d * np.sin(th), np.cos(th)]
            touch = hinge + e * L + n * LID_T + t3 * side_ * SIDE
            down, front_ = np.r_[d * np.sin(lean), -np.cos(lean)], np.r_[-d * np.cos(lean), -np.sin(lean)]
            return touch - down * TIP - front_ * HALF, rot(t3, -lean) @ topdown_R(az)

        def way(side_, az, lean):
            """Up out of the chest, across above the lid's edge, down behind it, then the arc: poses in order."""
            p, R = press(start, side_, az, lean)
            z = hinge[2] + depth * np.sin(OPEN) + 0.014 + TIP
            return [(np.r_[inside + t3[:2] * side_ * SIDE, z], R), (np.r_[p[:2], z], R), (p, R)]

        def misses(side_, az, lean):
            q, worst = r.q, 0.0
            for p, R in way(side_, az, lean) + [press(x, side_, az, lean) for x in np.radians([70, 55, 40, 25, 10, 0])]:
                q, ep, er = r.ik(p, R, q)
                worst = max(worst, ep + 0.03 * max(er - 0.05, 0))
            return worst
        now = held.plan.az + held.turn
        best = min(((a, b, c_) for c_ in np.radians([5, 12, 20, 28, 36]) for a in (1, -1) for b in (now, now + np.pi)),
                   key=lambda x: misses(*x) + 0.0005 * abs(wrap(x[1] - now)))
        s.note(side=best[0], lean=round(float(np.degrees(best[2]))), miss_mm=round(misses(*best) * 1000, 1))
        if misses(*best) > 0.012:
            return s.fail('unreachable')
        r.open(0.0)
        for (p, R), T in zip(way(*best), (0.8, 0.8, 0.6)):
            r.move_line(p, R, T)
        th = lambda u: start - (start + np.radians(3)) * min_jerk(u)
        ok, worst = r.follow(lambda u: press(th(u), *best)[0], lambda u: press(th(u), *best)[1], 3.0)
        r.hold(0.3)
        s.note(worst_mm=round(worst * 1000, 1), lag_mm=round(r.tracking_error() * 1000, 1))
        r.move_line(r.tcp() + [0, 0, 0.05], topdown_R(best[1]), 0.8, w_rot=0.08)
        r.home()
    return None
