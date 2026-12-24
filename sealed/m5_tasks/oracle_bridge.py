"""Feasibility oracle for bridge.py: reads the true poses (run_trials4.py --oracle only, never a model's program)
and uses the kit's actions2 skills: choose where the bridge goes (keep one pillar, find a spot for the other one
at a distance the plank spans with a 5-5.5 cm gap, reachable and clear of the plank), move that pillar there (the
jaws across the bridge's line, so that opening them does not touch the other pillar), then pick the plank at its
middle, carry it over the pillars turned along their line, correct with its true pose in the jaws, lower it onto
the pillars and let go. It only shows that the task is within this arm's and gripper's reach."""
import numpy as np

from actions2 import *

HOVER = 0.008            # the part's underside this far above where it goes before the final descent
SEAT = 0.001             # ... and this far above it when the jaw opens


def yaw_of(R):
    return float(np.arctan2(R[1, 0], R[0, 0]))


def fold(a, period):
    return (a + period / 2) % period - period / 2


def via_above(r, plan, z=0.08):
    if not plan.ok:
        return
    p = np.r_[plan.above[:2], max(z, plan.above[2])]
    ok, q = r.reach(p, plan.R, plan.q_pre)
    if ok:
        r.move_joints(q, 1.4, jaw=r.jaw(plan.gap_open))


def choose_layout(r, truth, s, gap=None):
    """(index of the pillar to move, its target xy, the bridge's line direction u (unit xy)). gap: the clear gap
    between the pillars (default 5-5.6 cm; others for scorer checks only)."""
    d = min(0.056 + s.w, s.L - s.w - 0.006) if gap is None else gap + s.w     # pillar centres this far apart
    pk, Rk = truth('plank')
    yk = yaw_of(Rk)
    uk, vk = np.array([np.cos(yk), np.sin(yk)]), np.array([-np.sin(yk), np.cos(yk)])
    best = None
    for keep in (0, 1):
        move = 1 - keep
        pa, _ = truth(f'pillar{keep}')
        pm, _ = truth(f'pillar{move}')
        for a in np.radians(np.arange(0, 360, 10)):
            u = np.array([np.cos(a), np.sin(a)])
            t = pa[:2] + d * u
            mid = (pa[:2] + t) / 2
            rt, rm = np.linalg.norm(t), np.linalg.norm(mid)
            if not (0.12 < rt < 0.22 and 0.12 < rm < 0.21):
                continue
            if not (WORKSPACE[0] + 0.03 < t[0] < WORKSPACE[1] - 0.03 and WORKSPACE[2] + 0.03 < t[1] < WORKSPACE[3] - 0.03):
                continue
            # the finished bridge (plank outline) and the moved pillar clear of the plank where it lies
            rel = t - pk[:2]
            du, dv = max(abs(rel @ uk) - s.L / 2, 0.0), max(abs(rel @ vk) - s.b / 2, 0.0)
            if np.hypot(du, dv) < s.w + 0.02:
                continue
            ends = [mid + u * s.L / 2 * k for k in (-1, 1)]
            if not all(WORKSPACE[0] + 0.01 < e[0] < WORKSPACE[1] - 0.01 and WORKSPACE[2] + 0.01 < e[1] < WORKSPACE[3] - 0.01
                       for e in ends):
                continue
            seg = np.linspace(ends[0], ends[1], 20)
            if (np.linalg.norm(seg[:, None, :] - np.array([pk[:2] + uk * a2 for a2 in np.linspace(-s.L / 2, s.L / 2, 13)])[None],
                               axis=2) < s.b + 0.02).any():
                continue
            cost = np.linalg.norm(t - pm[:2]) + 2 * abs(rm - 0.165)
            if best is None or cost < best[0]:
                best = (cost, move, t, u)
    return None if best is None else best[1:]


def move_pillar(r, truth, s, i, target, u):
    st = {}

    def find(attempt):
        pp, Rp = truth(f'pillar{i}')
        yp = yaw_of(Rp)
        goal = np.r_[target, 0.001]
        best = None
        for k in range(4):
            a = yp + k * np.pi / 2 + (np.pi if attempt % 2 else 0.0)
            # at the release, the closing axis square to the bridge's line: opening the jaw moves away from the
            # other pillar's side only sideways
            turn = float(fold(np.arctan2(u[1], u[0]) + np.pi / 2 - a, np.pi))
            p = plan_grasp(r, pp[:2], s.w, pp[2] + s.hp, floor=pp[2], ref=pp, az=[a],
                           later=[pose(goal + [0, 0, 0.02], turn), pose(goal, turn)])
            if best is None or p.cost < best[0].cost:
                best = (p, turn)
        st.update(goal=goal, turn=best[1])
        via_above(r, best[0])
        return best[0]

    with step(r, f'pick pillar {i}') as sp:
        held, why = pick(r, find, retries=2, tag=f'pillar{i}', set_down=0.002)
        if held is None:
            return sp.fail(why)
    with step(r, f'place pillar {i}') as sp:
        clear = []
        for name, rad, top in ((f'pillar{1 - i}', s.w + 0.03, s.hp), ('plank', s.L / 2 + s.w, s.t)):
            p, _ = truth(name)
            clear.append((p[:2], rad, top))
        carry(r, held, st['goal'] + [0, 0, HOVER], turn=st['turn'], clear=clear, margin=0.012)
        if not check_holding(r, held)['ok']:
            return sp.fail('dropped')
        lower(r, held, st['goal'], speed=0.02)
        r.hold(0.2)
        let_go(r, held, relax=True, open_to=s.w + 0.012, up=0.03, home=False)
        p = r.tcp()
        r.move_line(p + [0, 0, 0.03], held.R(), 0.6, w_rot=0.08)
    return None


def place_plank(r, truth, s):
    st = {}

    def mid_and_dir():
        p0, R0 = truth('pillar0')
        p1, R1 = truth('pillar1')
        t0, t1 = p0 + R0[:, 2] * s.hp, p1 + R1[:, 2] * s.hp
        u = (t1 - t0)[:2] / np.linalg.norm((t1 - t0)[:2])
        return (t0 + t1) / 2, u

    def find(attempt):
        pk, Rk = truth('plank')
        yk = yaw_of(Rk)
        mid, u = mid_and_dir()
        goal = mid + [0, 0, SEAT]
        best = None
        for k in (0, 1):
            a = yk + np.pi / 2 + k * np.pi + (np.pi if attempt % 2 else 0.0)     # closing across the plank
            turn = float(fold(np.arctan2(u[1], u[0]) - yk, np.pi))              # the plank's axis along u
            p = plan_grasp(r, pk[:2], s.b, pk[2] + s.t, floor=pk[2], ref=pk, az=[a],
                           later=[pose(goal + [0, 0, HOVER + 0.02], turn), pose(goal, turn)])
            if best is None or p.cost < best[0].cost:
                best = (p, turn)
        st.update(goal=goal, turn=best[1])
        via_above(r, best[0])
        return best[0]

    with step(r, 'pick plank') as sp:
        held, why = pick(r, find, retries=2, tag='plank', set_down=0.002)
        if held is None:
            return sp.fail(why)
    with step(r, 'plank onto pillars') as sp:
        goal, turn = st['goal'], st['turn']
        clear = []
        for i in range(2):
            p, _ = truth(f'pillar{i}')
            clear.append((p[:2], s.L / 2 + s.w, s.hp))
        carry(r, held, goal + [0, 0, HOVER], turn=turn, clear=clear, margin=0.012)
        if not check_holding(r, held)['ok']:
            return sp.fail('dropped')
        r.hold(0.3)
        mid, u = mid_and_dir()
        pk, Rk = truth('plank')
        err = pk[:2] - held.where(r)[:2]
        ax = Rk[:2, 0]
        dturn = float(fold(np.arctan2(u[1], u[0]) - np.arctan2(ax[1], ax[0]), np.pi))
        move_object(r, held, np.r_[mid[:2] - err, goal[2] + HOVER], turn=held.turn + dturn, T=0.6)
        r.hold(0.2)
        sp.note(err_mm=np.round(err * 1000, 1), dturn_deg=round(np.degrees(dturn), 1))
        lower(r, held, np.r_[mid[:2] - err, goal[2]], speed=0.02)
        r.hold(0.3)
        let_go(r, held, relax=True, open_to=s.b + 0.012, up=0.03)
    return None


def run(r, sk, truth=None, scene=None):
    s = scene
    lay = choose_layout(r, truth, s)
    if lay is None:
        return 'unreachable'
    i, target, u = lay
    return move_pillar(r, truth, s, i, target, u) or place_plank(r, truth, s)
