"""Milestone 7 prototype: the plate held under its rim (one finger below the brim, one above) and lowered into the nearest free slot.
A task program for run_trials6.py (perception from the camera only). Will move into library v6 if it works."""
from lib5 import *
import numpy as np

E = 0.010                # pad tips this far inside the rim
TIP = 0.0165             # pad centre to fingertip
GAP = 0.018              # jaw opening on the way in
RIM_OUT = 0.205          # near rim at least this far from the base before the finger goes under
PUSH_GAP = 0.046
THICK = 0.0025           # the plate's material
CLEAR = 0.0008           # fingertip over the table
PHI = np.radians(24)     # the plate tipped this far before the jaws close


def hand_R(az, beta):
    """Hand pointing outwards along azimuth az, beta below level, the moving jaw above the fixed one."""
    rad = np.array([np.cos(az), np.sin(az), 0.0])
    a = rad * np.cos(beta) + np.array([0, 0, -np.sin(beta)])
    x = rad * np.sin(beta) + np.array([0, 0, np.cos(beta)])
    return np.c_[x, np.cross(-a, x), -a], a, x


def ik_any(r, p, R, q0=None):
    best = None
    for roll in ([None] if q0 is not None else [0.0, np.pi / 2, -np.pi / 2, 2.7, -2.7]):
        q = q0 if roll is None else r.seed(p)
        if roll is not None:
            q[3], q[4] = 0.2, roll
        qq, ep, er = r.ik(p, R, q, iters=200)
        if best is None or ep + 0.05 * er < best[0]:
            best = (ep + 0.05 * er, ep < 0.003 and er < 0.05, qq)
    return best[1], best[2]


def push_out(r, c, R_, dist, top):
    """Push a round part outwards along the ray through its centre, its rim nested between the two open fingers."""
    az = float(np.arctan2(c[1], c[0]))
    rad = np.array([np.cos(az), np.sin(az)])
    sag = R_ - np.sqrt(R_ ** 2 - (PUSH_GAP / 2) ** 2)
    # TCP (fixed pad's face) is half a gap to the side of the ray
    for sgn in (1, -1):
        R = topdown_R(az + sgn * np.pi / 2)
        side = np.array([np.cos(az + sgn * np.pi / 2), np.sin(az + sgn * np.pi / 2)])
        start = np.r_[rad * (np.linalg.norm(c) - R_ + sag - 0.008 - 0.012) - side * PUSH_GAP / 2, TIP + 0.004]
        ok, q = r.reach(start, R, r.seed(start), loose=True)
        if ok:
            break
    r.log('push_out', ok=bool(ok), dist_mm=round(dist * 1000, 1), start_r=round(float(np.linalg.norm(start[:2])), 3))
    if not ok:
        return False
    up = start + [0, 0, 0.05]
    _, qu = r.reach(up, R, q, loose=True)
    r.move_joints(qu, 1.2, jaw=r.jaw(PUSH_GAP))
    r.move_line(start, R, 0.8, w_rot=0.08)
    end = start + np.r_[rad * (dist + 0.012), 0]
    r.move_line(end, R, (dist + 0.012) / 0.06, w_rot=0.08)
    r.move_line(end - np.r_[rad * 0.01, 0], R, 0.3, w_rot=0.08)
    r.move_line(end - np.r_[rad * 0.01, 0] + [0, 0, 0.05], R, 0.5, w_rot=0.08)
    r.home()
    return True


def run(r, sk):
    sc = see(r)
    plate, rack = sc.find('disc'), sc.find('rack')
    if plate is None or rack is None or not rack.rack.free:
        return 'perception'
    c, Rp, top = np.asarray(plate.disc['center']), float(plate.disc['radius']), float(plate.disc['top'])
    need = RIM_OUT - (np.linalg.norm(c) - Rp)
    if need > 0.002:
        if not push_out(r, c, Rp, need, top):
            return 'unreachable'
        sc = see(r)
        plate = sc.find('disc')
        if plate is None:
            return 'perception'
        c, Rp, top = np.asarray(plate.disc['center']), float(plate.disc['radius']), float(plate.disc['top'])
    rim = float(np.linalg.norm(c) - Rp)
    az = float(np.arctan2(c[1], c[0]))
    rad = np.array([np.cos(az), np.sin(az)])
    r.log('plate', rim_mm=round(rim * 1000, 1), R_mm=round(Rp * 1000, 1), top_mm=round(top * 1000, 1))
    # 1. the way in: only the fingertip fits under the brim. Its inner corner is TIPH(beta) above the table and the finger's
    #    face rises by tan(beta) back from there: take the pitch that gets furthest under.
    under = top - THICK
    depth = lambda b: min(E, (under - (9.0 * np.cos(b) / 1000 if b > np.radians(24) else 0.0085) - CLEAR) / np.tan(b))
    plan = None
    for beta in sorted(np.radians(np.arange(25, 51, 2.5)), key=lambda b: -depth(b)):
        e = float(max(depth(beta), 0.0015))
        R, a, x = hand_R(az, beta)
        h = 0.009
        for _ in range(5):
            tcp = np.r_[rad * (rim + e), h] - a * TIP
            ok, q = ik_any(r, tcp, R)
            if not ok:
                break
            q = q.copy()
            q[5] = r.jaw(GAP)
            low = float(r.hand_points(q)[:, 2].min())
            if abs(low - CLEAR) < 3e-4:
                break
            h += CLEAR - low
        if ok:
            plan = (beta, e, R, a, x, tcp, q, h)
            break
    if plan is None:
        return 'unreachable'
    beta, e, R, a, x, tcp, q, h = plan
    r.log('scoop', beta_deg=round(float(np.degrees(beta)), 1), e_mm=round(e * 1000, 1), tip_mm=round(h * 1000, 1), under_mm=round(under * 1000, 1))
    back = tcp - np.r_[rad * (e + 0.012), 0]
    ok, qb = r.reach(back, R, q)
    ok2, qa = r.reach(back + [0, 0, 0.05], R, qb)
    r.move_joints(qa, 1.4, jaw=r.jaw(GAP))
    r.move_line(back, R, 0.8)
    r.hold(0.2)
    r.move_line(tcp, R, 0.8)
    r.hold(0.2)
    r.log('under', tcp_err_mm=round(r.tracking_error() * 1000, 1))
    # 2. raise the near rim: the plate tips about the far edge of its floor; the hand turns until it lies along the plate
    rf = 0.5 * Rp
    piv, v = np.array([rim + Rp + rf, 0.0]), np.array([-(Rp + rf), under])
    h_err = h + (e * np.tan(beta)) - under                     # the finger's face is this far under the brim at the start

    def tip_up(u):
        m = min_jerk(u)
        t, bb = m * PHI, beta + m * (PHI - beta)
        w = np.array([v[0] * np.cos(t) + v[1] * np.sin(t), -v[0] * np.sin(t) + v[1] * np.cos(t)])
        aa = hand_R(az, bb)[1]
        ee = e * np.cos(beta) ** -1 if beta < 1.2 else e
        return np.r_[rad * (piv[0] + w[0]), piv[1] + w[1] + (1 - m) * h_err] + aa * (ee - TIP), bb
    r.follow(lambda u: tip_up(u)[0], lambda u: hand_R(az, tip_up(u)[1])[0], 1.5)
    r.hold(0.2)
    beta = PHI
    R, a, x = hand_R(az, beta)
    r.log('tipped')
    r.move_line(r.tcp() + a * (E - e), R, 0.6)
    r.hold(0.2)
    r.log('slid')
    # 3. close
    r.open(0.0, 0.5)
    r.hold(0.3)
    r.log('closed', gap_mm=round(r.gap() * 1000, 2))
    # 4. over the slot, then down with the lean the arm needs at each height
    k = rack.rack
    D, th = 2 * Rp, top
    grip = D - E + TIP                                          # plate's far edge to the pad centre (along the plate)
    off = th / 2 - 0.0012                                       # brim plane beyond the middle of the plate's thickness
    zs = np.linspace(k['wall_top'] + 0.010, k['floor'] + 0.003, 8)

    def way_down(i):
        s_xy = np.asarray(k['slots'][i], float)
        s_az, s_r = float(np.arctan2(s_xy[1], s_xy[0])), float(np.linalg.norm(s_xy))
        srad = np.array([np.cos(s_az), np.sin(s_az)])
        tcp_at = lambda zb, lean: np.r_[srad * (s_r + off - grip * np.sin(lean)), zb + grip * np.cos(lean)]
        leans, qq = [], None
        for zb in zs:
            got = None
            for deg in np.arange(0, 34, 1.5):
                t_ = np.radians(deg)
                ok, q1 = ik_any(r, tcp_at(zb, t_), hand_R(s_az, np.pi / 2 - t_)[0], qq)
                if ok:
                    got, qq = t_, q1
                    break
            leans.append(got)
        return s_az, tcp_at, leans
    for i in sorted(k['free'], key=lambda i: np.linalg.norm(k['slots'][i])):
        s_az, tcp_at, leans = way_down(i)
        if all(t_ is not None for t_ in leans):
            break
    r.log('slot', i=int(i), leans=[None if t_ is None else round(float(np.degrees(t_)), 1) for t_ in leans])
    if any(t_ is None for t_ in leans):
        return 'unreachable'
    leans = np.maximum.accumulate(np.array(leans)[::-1])[::-1]
    L = lambda zb: float(np.interp(zb, zs[::-1], leans[::-1]))
    # lift and tip down where it is, at a radius the arm likes, then swing
    p1 = r.tcp()
    r1 = np.linalg.norm(p1[:2])
    goal = tcp_at(zs[0], leans[0])
    gr, gz = np.linalg.norm(goal[:2]), goal[2] + 0.004
    b1 = np.pi / 2 - leans[0]

    def lift(u):
        m = min_jerk(u)
        return np.r_[rad * (r1 + m * (gr - r1)), p1[2] + min_jerk(min(1.0, u * 1.3)) * (gz - p1[2])]
    r.follow(lift, lambda u: hand_R(az, beta + min_jerk(u) * (b1 - beta))[0], 2.4)
    r.log('stood', gap_mm=round(r.gap() * 1000, 2))
    T = max(1.0, abs(wrap(s_az - az)) * gr / 0.15)
    r.follow(lambda u: np.r_[gr * np.cos(az + min_jerk(u) * wrap(s_az - az)), gr * np.sin(az + min_jerk(u) * wrap(s_az - az)), gz],
             lambda u: hand_R(az + min_jerk(u) * wrap(s_az - az), b1)[0], T)
    r.hold(0.3)
    zb = lambda u: zs[0] + min_jerk(u) * (zs[-1] - zs[0])
    r.follow(lambda u: tcp_at(zb(u), L(zb(u))), lambda u: hand_R(s_az, np.pi / 2 - L(zb(u)))[0], 1.8)
    r.hold(0.3)
    r.log('down', gap_mm=round(r.gap() * 1000, 2))
    r.open(0.016, 0.4)
    r.hold(0.2)
    Rt, at, _ = hand_R(s_az, np.pi / 2 - leans[-1])
    r.move_line(r.tcp() - at * 0.04, Rt, 0.8, w_rot=0.08)
    r.home()
    return None
