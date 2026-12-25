"""Reference program for driverstand.py on library v5: pick the screwdriver up across its handle, bring it in front of
the stand with the blade towards the arm, pitch the hand up by 90 degrees so that the blade points down over the hole,
look at the hanging shaft and centre it, let it down compliantly until the handle rests on the stand, open and back
out towards the base."""
from lib5 import *

SHAFT_R = 0.004          # the shaft's radius (task description: 7-9 mm across)
SHAFT_L = 0.040          # its length (3.6-4.2 cm)
STAGE_R = 0.17           # where the screwdriver is turned towards the stand (from the base)
CAM_XY = np.array([0.22, -0.30])       # the fixed camera stands over this point


def folded(pan):
    q = np.array(HOME, float)
    q[0] = pan
    return q


def blade_side(sc, handle):
    """Unit xy vector from the handle to the blade: the side on which there are points beyond the handle's end."""
    a = handle.box['u']
    q = sc.P[:, :2] - handle.center
    along, across_ = q @ a, np.abs(q @ [-a[1], a[0]])
    side = (across_ < 0.010) & (sc.P[:, 2] > 0.008) & (sc.P[:, 2] < 0.022)
    lo = handle.length / 2 + 0.006
    n = [int((side & (k * along > lo) & (k * along < lo + 0.03)).sum()) for k in (1, -1)]
    return (a if n[0] >= n[1] else -a), n


def find_parts(sc):
    stands = [p for p in sc.parts if p.top > 0.038 and p.box is not None and openings(p)]
    stand = max(stands, key=lambda p: p.top, default=None)
    if stand is None:
        return None, None
    handle = max((p for p in sc.parts if p != stand and p.box is not None and 0.019 < p.top < 0.032),
                 key=lambda p: p.n, default=None)
    return stand, handle


def shaft_centre(Q):
    """xy of the shaft from the points on the side of it that the camera sees."""
    c = np.median(Q[:, :2], axis=0)
    d = (c - CAM_XY) / np.linalg.norm(c - CAM_XY)             # away from the camera
    p = np.array([-d[1], d[0]])
    s = (Q[:, :2] - c) @ p
    return c + p * (np.percentile(s, 4) + np.percentile(s, 96)) / 2 + \
        d * (np.percentile((Q[:, :2] - c) @ d, 8) + SHAFT_R)


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        stand, handle = find_parts(sc)
        if stand is None or handle is None:
            return s.fail('perception', stand=stand is not None, handle=handle is not None)
        hole = openings(stand)[0].center
        psi = float(np.arctan2(hole[1], hole[0]))
        out = np.array([np.cos(psi), np.sin(psi)])
    with step(r, 'pick') as s:
        state = {}

        def find(attempt):
            sc = see(r) if attempt else state.setdefault('sc', first)
            _, h = find_parts(sc)
            if h is None:
                return None
            e, n = blade_side(sc, h)
            w = h.top - 0.001                                 # an octagon: as wide as it is high
            face = np.r_[h.center + e * h.length / 2, w / 2]    # the middle of the handle's front face
            turn = wrap(np.arctan2(-out[1], -out[0]) - np.arctan2(e[1], e[0]))
            a = np.arctan2(e[1], e[0]) + np.pi / 2
            later = [pose(np.r_[face[:2], 0.08], loose=True, tol=0.01),
                     pose(np.r_[out * (STAGE_R - h.length / 2), 0.09], turn=turn, tol=0.005)]
            plan = plan_grasp(r, h.center, w, h.top, ref=face, az=[a, a + np.pi], later=later, first_ok=False)
            plan.info.update(turn=turn, blade_az=float(np.arctan2(e[1], e[0])))
            state['len'] = h.length
            s.note(ok=plan.ok, reason=plan.reason, blade_points=n, turn=np.degrees(turn))
            return plan

        first = sc
        held, why = pick(r, find, set_down=0.002)
        if held is None:
            return s.fail(why)
    with step(r, 'stand it up') as s:
        move_object(r, held, np.r_[held.where(r)[:2], 0.08])
        stage, turn = np.r_[out * (STAGE_R - state['len'] / 2), 0.09], held.plan.info['turn']
        for _ in range(5):                                    # the shaft in the arm's own vertical plane, which goes
            tcp, _R = held.tcp_for(stage, turn)               # through the hand: it then hangs without a lean
            turn += wrap(np.arctan2(tcp[1], tcp[0]) + np.pi - held.plan.info['blade_az'] - turn)
        move_object(r, held, stage, turn=turn)
        above = np.r_[hole, stand.top + SHAFT_L + 0.014]
        why = reorient(r, held, np.pi / 2, pivot=held.where(r), to=above)
        if why:
            return s.fail(why)
    with step(r, 'let it down') as s:
        R = r.fk(r.q)[1]
        offs = []
        for _ in range(3):                                    # the hanging shaft over the hole, as the camera sees both
            r.hold(0.3)
            Q = r.look(VIEW)[1]
            Q = Q[(np.linalg.norm(Q[:, :2] - hole, axis=1) < 0.02) & (Q[:, 2] > stand.top + 0.007)
                  & (Q[:, 2] < stand.top + 0.040)]
            if len(Q) < 20:
                offs.append(len(Q))
                break
            off = shaft_centre(Q[Q[:, 2] < np.percentile(Q[:, 2], 2) + 0.020]) - hole
            offs.append((off * 1000).round(1))
            r.move_line(r.tcp() - np.r_[off, 0], R, 0.6, w_rot=0.03)     # sideways the arm has to turn a little
            if np.linalg.norm(off) < 0.001:
                break
        s.note(offsets_mm=offs)
        tcp, R = r.fk(r.q)
        z_to = tcp[2] - SHAFT_L - 0.014 + 0.001
        res = r.insert(tcp[:2], tcp[2], z_to, 2.5, R, lambda u: 1 - min_jerk(u), tangent(hole))
        s.note(seated=res[0], shift=res[1], tries=len(res[3]))
    with step(r, 'back out') as s:
        r.hold(0.3)
        r.open(r.gap() + 0.018, 0.5)
        r.hold(0.3)
        p0, R0 = r.fk(r.q)
        t = np.array([-out[1], out[0], 0.0])
        p1 = p0 + np.r_[-0.065 * out, 0.045]
        r.follow(lambda u: p0 + min_jerk(u) * (p1 - p0), lambda u: rot(t, 0.7 * min_jerk(u)) @ R0, 1.5, w_rot=0.1)
        r.move_joints(folded(r.q[0]), 1.0)
        r.home()
    return None
