"""Bottle on library v5: grip the lying bottle across its body, swing it out towards the coaster with the neck leading
(pointing away from the base), pitch the hand up to horizontal so that the neck comes up, and lower the bottle into the
coaster. The grasp and its turn are planned with plan_grasp / pick; the upright poses with tilt_pose."""
from lib5 import *

GRIP = 0.056              # m from the bottle's bottom to the pads' middle
CAMERA = np.array([0.20, -0.30])   # the fixed camera stands on this side of the table
FLOOR = 0.004             # the coaster's floor (task)


def bottle_geometry(parts):
    """The lying bottle from its points: axis a (towards the neck), bottom (xy), body radius, length."""
    P = np.vstack([p.P for p in parts])
    c = np.median(P[:, :2], axis=0)
    a = np.linalg.svd(P[:, :2] - P[:, :2].mean(0), full_matrices=False)[2][0]
    for _ in range(3):
        t = (P[:, :2] - c) @ a
        lo, hi = np.percentile(t, [0.5, 99.5])
        tops = [float(np.percentile(P[m, 2], 90)) for m in (t < lo + 0.014, t > hi - 0.014)]
        if tops[0] < tops[1]:                                         # the neck's end is the lower one
            a = -a
            continue
        body = (t > lo + 0.004) & (t < lo + 0.062)
        rad = float(np.percentile(P[body, 2], 95)) / 2
        # the axis: through the crest of the body (its highest points along its length)
        ts, ws = [], []
        n = np.array([-a[1], a[0]])
        w = (P[:, :2] - c) @ n
        for x in np.arange(lo + 0.004, lo + 0.062, 0.004):
            k = (t >= x) & (t < x + 0.004) & (P[:, 2] > 1.5 * rad)
            if k.sum() > 8:
                ts.append(x + 0.002)
                ws.append((np.percentile(w[k], 3) + np.percentile(w[k], 97)) / 2)
        f = np.polyfit(ts, ws, 1)
        c = c + n * f[1]
        a = (a + n * f[0]) / np.linalg.norm(a + n * f[0])
    t = (P[:, :2] - c) @ a
    lo, hi = np.percentile(t, [0.5, 99.5])
    return Rec(axis=a, bottom=c + a * lo, radius=rad, length=float(hi - lo), tops=tops)


def look(r):
    sc = see(r)
    dish = min((p for p in sc.parts if p.top < 0.026), key=lambda p: -np.linalg.norm(p.center), default=None)
    rest = [p for p in sc.parts if p is not dish and p.top >= 0.024]
    if dish is None or not rest:
        return None, None
    dish.before = sc.P_all
    b = bottle_geometry(rest)
    r.log('bottle', bottom=np.round(b.bottom, 4), az_deg=round(float(np.degrees(np.arctan2(b.axis[1], b.axis[0]))), 1),
          radius=round(b.radius, 4), length=round(b.length, 4), tops=np.round(b.tops, 4))
    return b, dish


def run(r, sk):
    with step(r, 'look') as s:
        b, dish = look(r)
        if b is None:
            return s.fail('perception')
        goal = np.asarray(dish.rim.center if dish.rim is not None else dish.center, float)
        psi = float(np.arctan2(goal[1], goal[0]))
        r.log('dish', center=np.round(goal, 4), top=round(dish.top, 4), kind=dish.kind)
    state = {}

    def find(attempt):
        q = b if attempt == 0 else look(r)[0]
        if q is None:
            return 'perception'
        neck = float(np.arctan2(q.axis[1], q.axis[0]))
        at = q.bottom + q.axis * GRIP
        ref = np.r_[q.bottom, q.radius]
        best = None
        for side in ((1, -1) if attempt % 2 == 0 else (-1, 1)):
            az = neck + side * np.pi / 2
            # the shortest way round for the wrist: its roll goes from the grasp's to the upright pose's
            roll0 = wrap(az - np.arctan2(at[1], at[0]))
            roll1 = side * np.pi / 2
            turn = roll1 + psi - roll0 - np.arctan2(at[1], at[0])
            mid = np.r_[radial(goal) * 0.13, 0.07]                # the bottle's bottom, neck outwards
            p = plan_grasp(r, at, 2 * q.radius, 2 * q.radius, ref=ref, az=[az],
                           later=[pose(mid, turn, loose=True, tol=0.006)])
            p.info.update(side=side, turn=turn, mid=mid)
            if p.ok and tilted(r, p.ref_local, goal, side, dish.top) is None:
                p.ok, p.reason = False, 'upright_unreachable'
            p.cost += (0 if p.ok else 10) + 0.3 * abs(turn)
            if best is None or p.cost < best.cost:
                best = p
        r.log('plan', ok=best.ok, reason=best.reason, side=best.info['side'],
              turn_deg=round(float(np.degrees(best.info['turn'])), 1), roll=round(best.roll, 2))
        return best

    with step(r, 'pick') as s:
        held, why = pick(r, find, retries=2, set_down=0.002)
        if held is None:
            return s.fail(why)
    info = held.plan.info
    with step(r, 'neck outwards') as s:
        p = held.where(r)
        move_object(r, held, np.r_[p[:2], 0.07], T=0.9)
        move_object(r, held, info['mid'], turn=info['turn'])
        if not check_holding(r, held)['ok']:
            return s.fail('dropped')
    with step(r, 'upright') as s:
        path = tilted(r, held.ref_local, goal, info['side'], dish.top)
        if path is None:
            return s.fail('unreachable')
        over, down = path
        why = reorient(r, held, np.pi / 2, to=over[0] + [0, 0, 0.03], T=3.0)
        if why:
            return s.fail(why)
        r.move_line(over[0], over[1], 0.9)
        r.hold(0.3)
        # the bottle's foot as the camera sees it, against the dish as the camera saw it: shift by the difference
        ax = (goal - CAMERA) / np.linalg.norm(goal - CAMERA)           # away from the camera: its near side is seen
        at = goal
        for _ in range(2):
            m = look_held(r, held, goal, ax, dish.before, box=(0.045, 0.045), z_min=dish.top + 0.002)
            if m is None:
                break
            off = ax * (m.front + m.slope * 0.03 + b.radius) + np.array([-ax[1], ax[0]]) * m.across
            r.log('foot', off_mm=np.round(off * 1000, 1), n=m.n, lean=round(m.lean, 3))
            if not 0.0015 < np.linalg.norm(off) < 0.025:
                break
            path = tilted(r, held.ref_local, at - off, info['side'], dish.top)
            if path is None:
                break
            at = at - off
            over, down = path
            r.move_line(over[0], over[1], 0.6)
            r.hold(0.3)
    with step(r, 'into the coaster') as s:
        effort = r.servo_effort()
        r.move_line(down[0], down[1], 1.6)
        r.hold(0.3)
        r.relax(down[1], effort)
        r.open(held.plan.gap_open, 0.5)
        r.hold(0.3)
        R = down[1]
        p = r.tcp()
        r.move_line(p + R[:, 2] * 0.06, R, 1.2, w_rot=0.1)            # straight back out, towards the base
        r.move_line(r.tcp() + [0, 0, 0.04], R, 0.6, w_rot=0.05)
        r.home()
    return None


def tilted(r, local, goal, side, wall_top):
    """[(TCP, R) over the coaster, (TCP, R) down in it] with the bottle upright, or None if out of reach."""
    out, q = [], None
    for z in (wall_top + 0.008, FLOOR + 0.0015):
        tcp, R, _ = tilt_pose(np.r_[goal, z], np.pi / 2, local, side)
        ok, q = r.reach(tcp, R, r.seed(tcp) if q is None else q)
        if not ok:
            r.log('upright_reach', z=z, tcp=np.round(tcp, 4))
            return None
        out.append((tcp, R))
    return out
