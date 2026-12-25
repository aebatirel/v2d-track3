"""Reference program for toolcaddy.py on library v5: the tin into a compartment (the one on the tin's side of the bar
first), then the caddy by its handle bar, jaws square to the bar, onto the middle of the shelf."""
from lib5 import *

FLOOR = 0.004            # the caddy's floor (task description)
BAR_W = 0.0115           # the bar's width (task description: 10-13 mm)

GRIP = 0.009             # the TCP this far below the bar's top


def folded(r, pan):
    """The folded arm (its hand high, close to the base) turned to a pan angle."""
    q = np.array(HOME, float)
    q[0] = pan
    return q


def swing_over(r, xy, az, gap):
    """From the folded arm to high above xy: turn with the arm folded, then reach out, so that nothing sweeps low
    over the caddy's bar."""
    p = np.r_[np.asarray(xy, float)[:2], 0.10]
    r.move_joints(folded(r, r.ik(p, topdown_R(az), r.seed(p))[0][0]), 1.2, jaw=r.jaw(gap))
    for z in (0.135, 0.125, 0.115, 0.105):
        p = np.r_[np.asarray(xy, float)[:2], z]
        q, miss, tilt = r.ik(p, topdown_R(az), r.seed(p), w_rot=0.05)     # far out the hand may tilt up here
        if miss < 0.008 and tilt < 0.7:
            r.move_joints(q, 1.0)
            return


def leave(r, held, open_to, z):
    """Let go, straight up (the hand kept upright) to TCP height z, where the pads are clear of the bar, fold the
    arm, then turn it away."""
    r.open(open_to, 0.4)
    r.hold(0.2)
    r.move_line(np.r_[r.tcp()[:2], z], held.R(), 1.0)
    r.move_joints(folded(r, r.q[0]), 1.0)
    r.home()


def span(x, q=1.0):
    return np.percentile(x, q), np.percentile(x, 100 - q)


def rect(xy):
    """Smallest rectangle round points seen from above: centre, azimuth of its long side, length, width."""
    best = None
    for a in np.radians(np.arange(0, 90, 1.0)):
        u, v = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
        (a0, a1), (b0, b1) = span(xy @ u), span(xy @ v)
        area = (a1 - a0) * (b1 - b0)
        if best is None or area < best[0]:
            c = u * (a0 + a1) / 2 + v * (b0 + b1) / 2
            best = (area, c, a, a1 - a0, b1 - b0)
    _, c, a, L, W = best
    return (c, a, L, W) if L >= W else (c, a + np.pi / 2, W, L)


def find_caddy(sc):
    """The caddy from the points of the high narrow part (the bar) and of what is under it."""
    bars = [p for p in sc.parts if np.percentile(p.P[:, 2], 99) > 0.053]
    if not bars:
        return None, ()
    bar = max(bars, key=lambda p: p.length)
    own = [p for p in sc.parts if p == bar or np.linalg.norm(p.center - bar.center) < 0.045]
    P = np.vstack([p.P for p in own])
    top = float(np.percentile(P[:, 2], 99))
    B = P[P[:, 2] > top - 0.006]
    c, a, L, W = rect(B[:, :2])
    u = np.array([np.sin(a), -np.cos(a)])                     # along the caddy, square to the bar
    lo, hi = span((P[P[:, 2] < 0.045][:, :2] - c) @ u)
    return Rec(part=bar, center=c, az=float(a), u=u, bar_w=float(W), top=top, lo=float(lo), hi=float(hi),
               P=P), own


def find_rest(sc, own):
    rest = [p for p in sc.parts if p not in own]
    shelf = max(rest, key=lambda p: p.length * p.width, default=None)
    tin = max((p for p in rest if p != shelf and p.length < 0.06), key=lambda p: p.n, default=None)
    return shelf, tin


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        cad, own = find_caddy(sc)
        if cad is None:
            return s.fail('perception', caddy=False)
        shelf, tin = find_rest(sc, own)
        if shelf is None or tin is None:
            return s.fail('perception', shelf=shelf is not None, tin=tin is not None)
        s.note(caddy=cad.center, length=cad.hi - cad.lo, bar_w=cad.bar_w, tin=(tin.length, tin.width))
    with step(r, 'tin in') as s:
        side = 1 if (tin.center - cad.center) @ cad.u > 0 else -1
        half = (cad.hi - cad.lo) / 2
        mid = cad.center + cad.u * (cad.hi + cad.lo) / 2
        off = (half + cad.bar_w / 2) / 2                      # the middle of a compartment
        v = np.array([-cad.u[1], cad.u[0]])                   # along the bar
        d = np.array([(tin.center - mid) @ cad.u * side, abs((tin.center - mid) @ v)])
        end = 0.085 * v * np.sign((tin.center - mid) @ v)      # beside the caddy, past the bar's end
        f = 0.0 if d[1] < 0.05 else 1 - 0.05 / d[1]           # where the straight way in passes the bar's post
        beside = d[0] + f * (off - d[0]) > off + 0.005        # ... the tin and the jaws pass well beside it
        orient = ('axis', float(np.arctan2(cad.u[1], cad.u[0])))
        held, why = None, 'unreachable'
        for k in (side, -side):
            cell = mid + k * off * cad.u
            via = None if k == side and beside or d[1] < 0.075 else cell + end + 0.014 * k * cad.u
            low = via is not None or (k == side and beside)
            dest = place_at(cell, z=FLOOR, hover=0.045 if low else cad.top + 0.008, orient=orient)
            swing_over(r, tin.center, np.arctan2(tin.center[1], tin.center[0]), tin.width + 0.026)
            held, why = pick_for(r, tin, dest, pads_above=0.006)
            if held is not None or why != 'unreachable':
                break
        if held is None:
            return s.fail(why)
        s.note(cell_side=int(k), beside=bool(beside), via=via, d=d, u=cad.u, mid=mid)
        turn = held.plan.info['turn']
        a = held.plan.az + turn                               # the moving jaw opens this way: leave it more room
        xy = held.plan.info['target'] - 0.005 * np.array([np.cos(a), np.sin(a)])
        move_object(r, held, np.r_[held.where(r)[:2], dest.hover], turn=turn)      # turn here, clear of the caddy
        if via is not None:                                   # round the end of the bar, then along it
            carry(r, held, np.r_[via, dest.hover], turn=turn)
        carry(r, held, np.r_[xy, dest.hover], turn=turn)
        if not check_holding(r, held)['ok']:
            return s.fail('dropped')
        lower(r, held, np.r_[xy, dest.z])
        leave(r, held, tin.width + 0.010, cad.top + PAD_HALF_H + 0.012)
    with step(r, 'caddy onto shelf') as s:
        state = {}

        def find(attempt):
            sc = see(r)
            cad, own = find_caddy(sc)
            shelf, _ = find_rest(sc, own)
            if cad is None or shelf is None:
                return None
            c, a, _, _ = rect(shelf.P[shelf.P[:, 2] > shelf.top - 0.005][:, :2])
            dest = place_at(c, z=shelf.top, hover=shelf.top + 0.012, gap=0.001)
            turn = wrap(a + np.pi / 2 - cad.az)               # the bar across the shelf
            turn = wrap(turn + np.pi) if abs(turn) > np.pi / 2 else turn
            n = np.arctan2(cad.u[1], cad.u[0])
            best = None
            for t in (turn, wrap(turn + np.pi)):
                later = [pose(np.r_[cad.center, dest.hover], tol=0.005), pose(np.r_[c, dest.hover], turn=t),
                         pose(np.r_[c, dest.z], turn=t)]
                plan = plan_grasp(r, cad.center, BAR_W, cad.top, z=cad.top - GRIP, clear=0.011,
                                  ref=np.r_[cad.center, 0.0], az=[n, n + np.pi], later=later, first_ok=False)
                plan.info.update(turn=t, target=c, height=cad.top)
                if best is None or plan.cost + abs(t) < best.cost + abs(best.info['turn']):
                    best = plan
            state['dest'] = dest
            if best.ok:
                swing_over(r, cad.center, best.az, best.gap_open)
            s.note(ok=best.ok, reason=best.reason, turn=np.degrees(best.info['turn']))
            return best

        held, why = pick(r, find, set_down=0.002, track_max=None)
        if held is None:
            return s.fail(why)
        dest, xy = state['dest'], held.plan.info['target']
        carry(r, held, np.r_[xy, dest.hover], turn=held.plan.info['turn'])
        if not check_holding(r, held)['ok']:
            return s.fail('dropped')
        lower(r, held, np.r_[xy, dest.z])
        leave(r, held, BAR_W + 0.024, r.tcp()[2] + GRIP + PAD_HALF_H + 0.006)
    return None
