"""Random straight hand paths close to the arm's base, no task, commands only (nothing is simulated but the kinematics): python3 self_stress.py <seed> <n>
SELF_FREE=0 switches the rule off. Counts paths whose commanded arm touches itself, and how far the hand misses its line."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
task = os.path.join(run.PARENT, 'programs5', 'mug.py')
run.CFG.update(robot='panda', lib='changed8', time_limit=1e9, task='mug', program=task)
run.use_robot('panda', 'changed8'); run.use_robot = lambda *a: None
import mujoco, numpy as np, programs.harness as K
from embodiments import twofinger as T
from actions2 import topdown_R
got = []
B = K.Robot


class Stop(Exception): pass


def rb(*a, **k):
    got.append(B(*a, **k)); raise Stop


K.Robot = rb
try: K.run_trial('mug', 73300, program=task, strict=True, time_limit=60, wall_limit=60, diagnostics=False)
except Stop: pass
r, rng = got[0], np.random.default_rng(int(sys.argv[1])); arm = r._arm
rule, arm.free = arm.free, arm.free or 0.01
look = arm.self_room; base, R = np.array(T.C.BASE_XY), []
arm.free = rule
pairs = T._self_pairs(arm.mk)


def room(a):
    f, p, arm.free, arm.pairs = arm.free, arm.pairs, 0.01, pairs
    try: return look(a)
    finally: arm.free, arm.pairs = f, p


r.time_limit = None; r._budget = lambda *a: None
while len(R) < int(sys.argv[2]):
    ang, d = rng.uniform(-2.6, 0.4, 2), rng.uniform(0.24, 0.45, 2)               # around the base, on the side of the work area
    P = [np.r_[base + d[i] * np.array([np.cos(ang[i]), np.sin(ang[i])]), rng.uniform(0.02, 0.15)] for i in (0, 1)]
    if np.linalg.norm(P[1] - P[0]) > 0.35: continue
    az = rng.uniform(-np.pi, np.pi); turn = rng.uniform(-2, 2)
    ok, q = r.reach(P[0], topdown_R(az), r.seed(P[0]))
    ok2, _ = r.reach(P[1], topdown_R(az + turn), q)
    if not (ok and ok2): continue
    arm.a_des = r._arm_of(q); r._P = np.empty((0, T.C.N + 1)); r._holding = r._going_home = r._down = r._up = r._opened = r._step_off = False
    n0 = len(r.events) if hasattr(r, 'events') else 0
    u = T.min_jerk
    good, miss = r.follow(lambda s: P[0] + u(s) * (P[1] - P[0]), lambda s: topdown_R(az + u(s) * turn), 2.0)
    path = r._P[:, :T.C.N]
    R.append((min(room(a) for a in path[::3]), miss, any(e['ev'] == 'held_back' for e in r.events[n0:])))
R = np.array(R, float)
print(f'rule {1000 * rule:.0f} mm: {len(R)} paths; own links touch in {int((R[:, 0] <= 0).sum())}, nearer than 5 mm in {int((R[:, 0] < 0.005).sum())}, nearest {1000 * R[:, 0].min():.1f} mm; hand off its line by > 4 mm in {int((R[:, 1] > 0.004).sum())}; stopped short in {int(R[:, 2].sum())}')
sweep = lambda q0: r._sweep(np.vstack([np.r_[r._arm_of(q0), r._P[0][T.C.N]], r._P[::4], r._P[-1]]))
# straight in the joints between two such places
Q = []
while len(Q) < int(sys.argv[2]):
    q = []
    while len(q) < 2:
        a, d = rng.uniform(-2.6, 0.4), rng.uniform(0.24, 0.45); p = np.r_[base + d * np.array([np.cos(a), np.sin(a)]), rng.uniform(0.02, 0.15)]
        ok, x = r.reach(p, topdown_R(rng.uniform(-np.pi, np.pi)), r.seed(p))
        if ok: q.append(x)
    arm.a_des = r._arm_of(q[0]); r._P = np.empty((0, T.C.N + 1)); r._holding = r._going_home = r._down = r._up = r._opened = r._step_off = False
    n0 = len(r.events); r.move_joints(q[1], 1.0); ev = [e['ev'] for e in r.events[n0:]]
    Q.append((min(room(a) for a in r._P[::3, :T.C.N]), 'joints_round' in ev, 'no_way_round' in ev, np.abs(r._P[-1][:T.C.N] - r._arm_of(q[1])).max(), min(float(r.hand_points(r._pack(c[:T.C.N], c[T.C.N]))[:, 2].min()) for c in r._P[::4]), sweep(q[0]) if 'joints_round' in ev else -1.0))
Q = np.array(Q, float)
print(f'   joint moves: {len(Q)}; own links touch in {int((Q[:, 0] <= 0).sum())}, nearer than 3 mm in {int((Q[:, 0] < 0.003).sum())}, nearest {1000 * Q[:, 0].min():.1f} mm; went round {int(Q[:, 1].sum())}, no way round {int(Q[:, 2].sum())}; end missed {int((Q[:, 3] > 1e-3).sum())}')
print(f'   hand into the table on {int((Q[:, 4] < 0).sum())} joint moves, lowest {1000 * Q[:, 4].min():.0f} mm')
w = 1000 * Q[Q[:, 5] >= 0, 5]
if len(w): print(f'   {len(w)} detours, sideways while low: median {np.median(w):.0f} mm, > 20 mm in {int((w > 20).sum())}, > 40 mm in {int((w > 40).sum())}, worst {w.max():.0f} mm')
