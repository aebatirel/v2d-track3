"""Hob on library v5: turn the knob a quarter turn clockwise, then stand the pan on the burner with its handle away
from the knob. The hob is measured from its own points in the look (top face, burner plate, knob); the rest is
plan_grasp / move_object for the knob and pick_for / put for the pan."""
from lib5 import *

BURNER = 0.004                                   # the burner plate stands this far above the hob's top (task)


def hob_geometry(part):
    """Top height, long axis u (burner -> knob), middle, burner centre and knob (centre, top) from the hob's points."""
    P = np.asarray(part.P)
    z = P[:, 2]
    h, e = np.histogram(z[(z > 0.015) & (z < 0.040)], bins=np.arange(0.015, 0.0405, 0.001))
    zt = e[int(np.argmax(np.convolve(h, [1, 1, 1], 'same')))] + 0.0005
    zt = float(np.median(z[np.abs(z - zt) < 0.002]))
    K = P[z > zt + 0.010]                                             # the knob's bar
    if len(K) < 25:
        return None
    T = P[(np.abs(z - zt) < 0.007)][:, :2]                            # the top face with the burner on it
    best = None
    for a in np.radians(np.arange(0, 90, 0.5)):                       # its smallest rectangle
        u = np.array([np.cos(a), np.sin(a)])
        v = np.array([-u[1], u[0]])
        lo, hi = np.percentile(T @ np.c_[u, v], [0.5, 99.5], axis=0)
        if best is None or np.prod(hi - lo) < best[0]:
            best = (np.prod(hi - lo), u, v, lo, hi)
    _, u, v, lo, hi = best
    c = u * (lo[0] + hi[0]) / 2 + v * (lo[1] + hi[1]) / 2
    if hi[1] - lo[1] > hi[0] - lo[0]:
        u, v = v, u
    ktop = float(np.percentile(K[:, 2], 90))
    kt = K[K[:, 2] > ktop - 0.004][:, :2]
    k = (np.percentile(kt @ np.c_[u, v], 2, axis=0) + np.percentile(kt @ np.c_[u, v], 98, axis=0)) / 2
    knob = k[0] * u + k[1] * v
    if (knob - c) @ u < 0:
        u = -u
    v = np.array([-u[1], u[0]])
    # the bar's turn, clockwise from lying across u: the direction of its smallest rectangle
    best = min((float(np.prod(np.ptp(kt @ np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]), axis=0))), a)
               for a in np.radians(np.arange(0, 90, 1.0)))[1]
    e = np.ptp(kt @ np.array([[np.cos(best), -np.sin(best)], [np.sin(best), np.cos(best)]]), axis=0)
    bar = best if e[0] >= e[1] else best + np.pi / 2                  # azimuth of the bar's long side
    turned = float(np.arctan2(v[1], v[0]) - bar)
    turned = (turned + np.radians(30)) % np.pi - np.radians(30)       # in (-30, 150) deg
    # the burner: what is about 4 mm above the top on the other half
    B = P[(np.abs(z - zt - BURNER) < 0.0018) & ((P[:, :2] - c) @ u < 0.01)][:, :2]
    m = np.median(B, axis=0)
    for _ in range(4):
        m = (lambda Q: (np.percentile(Q, 2, axis=0) + np.percentile(Q, 98, axis=0)) / 2)(
            B[np.linalg.norm(B - m, axis=1) < 0.038])
    return Rec(top=zt, u=u, v=v, center=c, length=float(abs(hi - lo).max()), width=float(abs(hi - lo).min()),
               knob=knob, knob_top=ktop, burner=m, n_burner=len(B), turned=turned)


def rim_offset(r, held, pan, xy):
    """Where the held pan's axis is seen from xy (m): a circle of the pan's radius through the most points of its wall
    (from 1 cm above its bottom to its rim), leaving out the directions where the fingers are. None if too little of
    it is seen."""
    _, P = r.look(VIEW)
    z0 = float(held.where(r)[2])
    D = P[:, :2] - xy
    jaw = held.R()[:2, 0]
    k = ((P[:, 2] > z0 + 0.010) & (P[:, 2] < z0 + pan.top + 0.004)
         & (np.linalg.norm(D, axis=1) < pan.rim.radius + 0.016)
         & (np.abs(D @ jaw) < np.cos(np.radians(35)) * np.linalg.norm(D, axis=1)))
    Q, best, n = D[k], None, 0.0
    if len(Q) >= 40:
        g = np.arange(-0.014, 0.0141, 0.001)
        for x in g:
            for y in g:
                d = np.linalg.norm(Q - [x, y], axis=1) - pan.rim.radius
                c = float((np.abs(d) < 0.0025).mean()) - 0.004 * np.hypot(x, y) * 1000
                if c > n:
                    best, n = np.array([x, y]), c
    arc, share = 0, 0.0
    if best is not None:
        q = (Q - best)[np.abs(np.linalg.norm(Q - best, axis=1) - pan.rim.radius) < 0.0025]
        arc = 15 * len(set((np.degrees(np.arctan2(q[:, 1], q[:, 0])) // 15).tolist()))
        share = len(q) / len(Q)
    r.log('rim_offset', off_mm=None if best is None else np.round(best * 1000, 1), points=len(Q), share=round(share, 2),
          arc_deg=arc)
    return best if arc >= 75 and share > 0.4 and np.abs(best).max() < 0.0135 else None


def look(r):
    sc = see(r)
    if len(sc.parts) < 2:
        return None, None
    hob = max(sc.parts, key=lambda p: np.ptp(p.P[:, 0]) * np.ptp(p.P[:, 1]))
    cups = [p for p in sc.all('cup') if p != hob]
    g = hob_geometry(hob)
    if g is not None:
        r.log('hob', top=round(g.top, 4), size=[round(g.length, 3), round(g.width, 3)], knob=np.round(g.knob, 4),
              knob_top=round(g.knob_top, 4), burner=np.round(g.burner, 4), n=g.n_burner,
              turned_deg=round(float(np.degrees(g.turned)), 1),
              axis_deg=round(float(np.degrees(np.arctan2(g.u[1], g.u[0]))), 1),
              burner_uv=np.round([(g.burner - g.center) @ g.u, (g.burner - g.center) @ g.v], 4))
    return g, (cups[0] if cups else None)


def shift_part(p, d):
    """Move what the camera saw of a cup by d (xy)."""
    p.center = np.asarray(p.center, float) + d
    p.rim['center'] = np.asarray(p.rim['center'], float) + d
    p.P = p.P + np.r_[d, 0.0]


def turn_knob(r, g, done):
    """Grasp the knob's bar, `done` rad clockwise from off now, and turn it to a quarter turn. Returns (label or None,
    the camera's error (xy, m): where it saw the knob minus where the jaws, closed on it both ways, felt it)."""
    turn = done - np.pi / 2
    state = dict(g=g)

    def find(attempt):
        if attempt:
            state['g'] = look(r)[0]
        q = state['g']
        if q is None:
            return 'perception'
        az = float(np.arctan2(q.u[1], q.u[0])) - done                 # square to the bar
        k = np.r_[q.knob, q.top]
        psi = float(np.arctan2(k[1], k[0]))

        def wrist(p):                                                 # keep the wrist's roll small at both ends
            return True, max(abs(wrap(p.az - psi)), abs(wrap(p.az + turn - psi)))
        return plan_grasp(r, q.knob, 0.011, q.knob_top, z=q.top + PAD_HALF_H + 0.003, floor=q.top, ref=k,
                          az=[az, az + np.pi], later=[pose(k, turn / 2), pose(k, turn)], check=wrist, first_ok=False)
    held, why = pick(r, find, retries=2, lift=0.0, track_max=None)
    if held is None:
        return why, None
    # The knob turns about its own axis, the hand about where it thinks that is: free of the knob, note the effort
    # that only holds the arm up; then after each part of the turn take the hand's measured place as the command, so
    # that the arm does not wind up against the knob and kick it when the jaw opens.
    R = held.R()
    r.relax(R)
    r.open(r.gap() + 0.006, 0.3)
    r.hold(0.3)
    held.effort = r.servo_effort()
    r.open(0.004, 0.4)
    r.relax(R, held.effort)
    felt = [(R[:2, 0].copy(), held.where(r)[:2])]                     # across the jaws the bar's middle is known
    n = max(1, int(np.ceil(abs(turn) / np.radians(23))))
    for i in range(1, n + 1):
        move_object(r, held, held.where(r), turn=turn * i / n, T=0.8)
        r.relax(held.R(), held.effort)
    felt.append((held.R()[:2, 0].copy(), held.where(r)[:2]))
    seen = np.asarray(state['g'].knob, float)
    A = np.array([a for a, _ in felt])
    err = np.linalg.lstsq(A, np.array([a @ (seen - w) for a, w in felt]), rcond=None)[0]
    r.log('camera_error', mm=np.round(err * 1000, 1))
    let_go(r, held, relax=True, step_off=0.006, up=0.05)
    return None, err if abs(turn) > 1.2 and np.linalg.norm(err) < 0.012 else None


def run(r, sk):
    with step(r, 'look') as s:
        g, pan = look(r)
        if g is None or pan is None:
            return s.fail('perception', hob=g is not None, pan=pan is not None)
    err = np.zeros(2)
    done = 0.0                                                        # the knob is off: the bar lies across u
    for turn_i in range(2):
        with step(r, f'knob {turn_i + 1}') as s:
            why, e = turn_knob(r, g, done)
            err = err if e is None else e
            if why:
                return s.fail(why)
            g2, pan = look(r)
            if g2 is None or pan is None:
                return s.fail('perception', hob=g2 is not None, pan=pan is not None)
            if abs(g2.turned - np.pi / 2) < np.radians(8):
                break
            g, done = g2, g2.turned                                   # it sprang back or went on: once more
    with step(r, 'pan') as s:
        burner = np.asarray(g2.burner, float) - err
        for attempt in range(3):
            if attempt:                                               # look again; the second time as seen
                pan = look(r)[1]
            if pan is None or pan.handle is None:
                return s.fail('perception', handle=False)
            if attempt != 1:
                shift_part(pan, -err)
            dest = place_at(burner, z=g2.top + BURNER, hover=g2.knob_top + 0.012, gap=0.001,
                            orient=('handle', float(np.arctan2(-g2.u[1], -g2.u[0]))))
            dest.footprint = False                                    # the body's own axis over the burner
            held, why = pick_for(r, pan, dest, retries=0, track_max=None)   # a stiff pan: the jaw's gap tells
            if held is not None or why != 'grasp_miss':
                break
        if held is None:
            return s.fail(why, detail=why.detail)
        # over the burner: look at the pan's rim (the camera's error is the same for both, and a large turn in the
        # hand turns the error of the grasp round with it) and shift the pan's axis over the burner's
        xy = burner
        carry(r, held, np.r_[xy, dest.hover], turn=held.plan.info['turn'],
              clear=[(g2.center, 0.10, g2.knob_top)])
        r.hold(0.3)
        if not check_holding(r, held)['ok']:
            return s.fail('dropped')
        off = rim_offset(r, held, pan, np.asarray(g2.burner, float))
        if off is not None:
            xy = xy - off
        lower(r, held, np.r_[xy, dest.z], speed=0.02)
        r.hold(0.3)
        let_go(r, held, relax=True, open_s=0.6, step_off=0.004, up=0.055)
    return None
