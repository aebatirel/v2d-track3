"""N1f logic test of perc2's main loop + HAND_RECOVER pass with REC_BACK and REC_CONTINUE (CPU, fake FoundationPose).
Fake data as mock_loop3: stored G1 ep 23 track; proposals 0 = stored pose, 1 = frame-145 grip carried by the palm,
2 = stored pose shifted 5 cm; ACCEPT_M 0.08 so the carried pose passes (run through mock_accept.py).
Scenarios:
 A  flags off: new perc2 == committed N1e perc2 (poses, GLOG, recover_log), with and without HAND_RECOVER.
 B  REC_BACK=6: pass starts at held_at-5; forward part (accepted frames > held_at, end) identical to A; only frames
    in [start, end) change.
 C  REC_CONTINUE=1, hand unmeasured from frame 250 (forward acceptance stops), table test failing on frames 260-264:
    set_last(acc[last]) then track_one on every frame last+1..N-1 in order, on depth zeroed exactly where drop_map
    (others' final poses at that frame) says; held frames keep the last plausible world pose; other objects unchanged.
 D  C plus a fake second event of the same object (frame 300, held_at 290): continuation stops at 291-REC_BACK and
    frames from there keep the no-continuation result.
 E  no-harm: with REC_BACK/REC_CONTINUE on and no separation event (hand guard on, hands unmeasured), poses equal A's."""
import json, re, sys, time, os, types, numpy as np, trimesh
from scipy.spatial.transform import Rotation as Rot
sys.path.insert(0, '/home/user/v2d-track3/pipeline')
import hand_guard, stack_split
I = json.load(open(sys.argv[1]))['23']; OUT = sys.argv[2]; OLD = sys.argv[3]          # OLD: committed N1e perc2.py
PZ = np.load(I['g1']); names = [k[6:] for k in PZ.files if k.startswith('cam_T_')]
W_C = PZ['world_T_cam'].astype(float); N = len(W_C)
ST = {n: PZ[f'cam_T_{n}'].astype(float) for n in names}
H = np.load(I['hands']); J = H['joints_right']
def carried(n, i, g=145):
    gw = W_C[g] @ ST[n][g]; Tw = gw.copy(); Tw[:3, 3] += J[i, 0] - J[g, 0]; return np.linalg.inv(W_C[i]) @ Tw
def shifted(n, i):
    X = ST[n][i].copy(); X[:3, 3] += 0.05; return X
FUN = [lambda n, i: ST[n][i], carried, shifted]
CARR = {n: np.stack([carried(n, i) for i in range(N)]) for n in names}
class Est:
    def __init__(s, n): s.n, s.i, s.mode, s.calls = n, 0, 0, []
    def register(s, K, rgb, depth, ob_mask, iteration):
        s.mode = int(np.flatnonzero(ob_mask[0])[0]); s.calls.append(('reg', rgb)); return FUN[s.mode](s.n, rgb)
    def track_one(s, rgb, depth, K, iteration):
        s.i = rgb; X = FUN[s.mode](s.n, s.i); s.calls.append(('track', rgb, depth.copy(), X.copy())); return X
def set_last(est, X):                                        # exact match to a mode's pose at any frame, else keep mode
    for m, f in enumerate(FUN):
        A = CARR[est.n] if m == 1 else (ST[est.n] if m == 0 else None)
        if A is not None and np.abs(A - X).max(axis=(1, 2)).min() < 1e-12:
            est.mode = m; break
    est.calls.append(('set', X.copy()))
MASKS = [np.zeros((8, 8), bool) for _ in range(3)]
for j, m in enumerate(MASKS): m[0, j] = True; m[4:, 4:] = True
meshes = {n: trimesh.load(f'/home/user/v2d-track3/meshes/library_v2/{n}.glb', force='mesh') for n in names}
DEPTHS = [np.full((8, 8), 0.001 + 1e-7 * k) for k in range(N)]                          # frame id readable from depth
_real_drop = stack_split.drop_map
DROPS = {}
def drop_wrap(others_cam, depth, K, **kw):                  # real map plus one known pixel on row 7 (masks keep row 0)
    k = int(round((depth[0, 0] - 0.001) * 1e7)); d = _real_drop(others_cam, depth, K, **kw).copy(); d[7, 4 + k % 4] = True
    DROPS[k] = (d, [np.asarray(o).copy() for o in others_cam]); return d
stack_split.drop_map = drop_wrap
def run(src, hg_on=True, recover=True, back=0, cont=False, tail_gap=False, no_hands=False, pl_off=None, fake2=False):
    cfg = src[src.index('HAND_RECOVER = HG is not None'):src.index('def low5')]
    src_c = src[src.index('def candidates('):src.index('GLOG = {}\n')]
    loop = src[src.index('GLOG = {}\n'):src.index("np.savez(f'{OUT}/poses.npz'")]
    ests = {n: Est(n) for n in names}; DROPS.clear()
    pts = {n: np.asarray(trimesh.sample.sample_surface(meshes[n], 600, seed=0)[0]) for n in names}
    LOG = []
    os.environ.update(GUARD_DUMP='0', HAND_RECOVER='1' if recover else '0', REC_MIN_PX='1', REC_BACK=str(back), REC_CONTINUE='1' if cont else '0')
    HG = hand_guard.HandGuard(I['hands'], W_C, pts) if hg_on else None
    if HG is not None and tail_gap: HG.M['right'][250:] = False
    if HG is not None and no_hands: HG.M['right'][:] = False; HG.M['left'][:] = False
    if HG is not None and fake2:
        orig = HG.separated
        def sep2(n, i, X):
            r = orig(n, i, X)
            if r and n == 'wooden_piece_1':
                HG.seps.append({'object': n, 'frame': 300, 'hand': 'right', 'held_at': 290, 'grip': HG.seps[-1]['grip']})
            return r
        HG.separated = sep2
    plaus = (lambda n, p, i: True) if pl_off is None else (lambda n, p, i: not (n == pl_off[0] and pl_off[1] <= i < pl_off[2]))
    env = dict(np=np, time=time, json=json, os=os, trimesh=trimesh, Rot=Rot, hand_guard=hand_guard, names=names, ests=ests, N=N,
               W_C=W_C, KR=np.array([[10., 0, 4], [0, 10., 4], [0, 0, 1]]), REG_ITERS=1, TRACK_ITERS=1, meshes=meshes,
               rgb=lambda x: x, rc=list(range(N)), depths=DEPTHS, MASK={n: MASKS[0] for n in names},
               TRACK_GUARD=True, GUARD_EVERY=10, GUARD_K=4, OUT=OUT, plausible=plaus, low5=lambda n, p, i: 0.0,
               _DETC={}, detect=lambda i: (MASKS, np.array([[1.0, 0.5, 0.2], [0.9, 0.4, 0.1]]), [0, 1], [0, 1]),
               set_last=set_last, log=lambda *a: LOG.append(' '.join(map(str, a))), HG=HG, poses={})
    exec(cfg, env); exec(src_c, env)
    # snapshot of the base track (end of the main loop) for the continuation checks
    loop_main, loop_rec = loop[:loop.index('if HAND_RECOVER:\n    import stack_split')], loop[loop.index('if HAND_RECOVER:\n    import stack_split'):]
    exec(loop_main, env); base = {n: env['poses'][n].copy() for n in names}; ncalls = {n: len(ests[n].calls) for n in names}
    exec(loop_rec, env)
    R = json.load(open(f'{OUT}/recover_log.json')) if env.get('HAND_RECOVER') else None
    return dict(poses=env['poses'], base=base, glog=env['GLOG'], rec=R, log=LOG, ests=ests, ncalls=ncalls, drops=dict(DROPS))
def same(a, b): return all(np.array_equal(a[n], b[n]) for n in names)
def nosec(x):                                               # timing fields differ run to run
    return re.sub(r'"sec": [0-9.]+', '"sec": 0', json.dumps(x, default=str))
os.makedirs(OUT, exist_ok=True); ok = True
old, new = open(OLD).read(), open('/home/user/v2d-track3/pipeline/perc2.py').read()
def chk(name, cond):
    global ok; ok &= bool(cond); print(('ok   ' if cond else 'FAIL ') + name)
# A
for rec in (False, True):
    a, b = run(old, recover=rec), run(new, recover=rec)
    chk(f'A recover={rec}: poses equal old', same(a['poses'], b['poses']))
    chk(f'A recover={rec}: GLOG equal old', nosec(a['glog']) == nosec(b['glog']))
    if rec:
        chk('A: recover_log equal old', nosec(a['rec']) == nosec(b['rec']))
A = b; ev = A['rec']['events'][0]; print('   A event:', {k: ev[k] for k in ('object', 'frame', 'held_at', 'start', 'end', 'accepted', 'first', 'last', 'interpolated')})
n, gh = ev['object'], ev['held_at']
# B
B = run(new, back=6); eb = B['rec']['events'][0]; print('   B event:', {k: eb[k] for k in ('start', 'end', 'accepted', 'first', 'last', 'interpolated')})
chk('B: start = held_at-5', eb['start'] == gh + 1 - 6)
fa = sorted({c['frame'] for c in A['rec']['candidates'] if c['accepted']})
fb = sorted({c['frame'] for c in B['rec']['candidates'] if c['accepted']})
chk('B: forward accepted frames and end as A', [f for f in fb if f > gh] == fa and eb['end'] == ev['end'])
chk('B: candidates tried on back frames', sorted({c['frame'] for c in B['rec']['candidates'] if c['frame'] <= gh}) == [f for f in range(gh - 5, gh + 1) if hand_guard.HandGuard(I['hands'], W_C, {m: np.zeros((1, 3)) for m in names}).M['right'][f]])
chg = [k for k in range(N) if not np.array_equal(B['poses'][n][k], A['poses'][n][k])]
print('   B: back frames accepted', [f for f in fb if f <= gh], 'frames changed vs A', chg[:12])
chk('B: changes only inside [start, end)', all(eb['start'] <= k < eb['end'] for k in chg))
chk('B: other object unchanged', all(np.array_equal(B['poses'][m], A['poses'][m]) for m in names if m != n))
# C
TG = (n, 260, 265)
C0 = run(new, tail_gap=True, pl_off=TG); C = run(new, tail_gap=True, pl_off=TG, cont=True)
ec = C['rec']['events'][0]; print('   C event:', {k: ec[k] for k in ('start', 'end', 'accepted', 'first', 'last', 'continued')})
k1 = ec['last']
calls = C['ests'][n].calls[C['ncalls'][n]:]
trk = [c for c in calls if c[0] == 'track']; sets = [i for i, c in enumerate(calls) if c[0] == 'set']
chk('C: last accepted before the tail gap', k1 is not None and k1 < 250)
chk('C: set_last(acc[last]) before the first continuation track_one', sets and np.allclose(calls[sets[0]][1], C['poses'][n][k1]) and
    sets[0] < [i for i, c in enumerate(calls) if c[0] == 'track'][0])
chk('C: track_one on every frame last+1..N-1 in order', [c[1] for c in trk] == list(range(k1 + 1, N)))
dd = all(np.array_equal(c[2], np.where(C['drops'][c[1]][0], 0, DEPTHS[c[1]]).astype(np.float32)) for c in trk)
chk('C: depth zeroed exactly on the drop map', dd and all(c[2].dtype == np.float32 for c in trk) and all((c[2] == 0).sum() >= 1 for c in trk))
RP = {m: np.asarray(trimesh.sample.sample_surface(meshes[m], 100000, seed=0)[0]) for m in names}
oth = [m for m in names if m != n]
chk('C: drop map built from the other objects\' final poses at that frame',
    all(np.allclose(C['drops'][k][1][q], RP[m] @ C['poses'][m][k][:3, :3].T + C['poses'][m][k][:3, 3]) for k in range(k1 + 1, N) for q, m in enumerate(oth)))
lw = W_C[259] @ C['poses'][n][259]
chk('C: frames 260-264 hold the last plausible world pose', all(np.allclose(W_C[k] @ C['poses'][n][k], lw) for k in range(260, 265)))
exp = [k for k in range(k1 + 1, N) if not 260 <= k < 265]
chk('C: other continuation frames = track_one outputs', all(np.array_equal(C['poses'][n][c[1]], c[3]) for c in trk if c[1] in exp))
chk('C: continuation follows the recovered (carried) mode, not the base track', all(np.allclose(C['poses'][n][k], CARR[n][k]) for k in exp))
chk('C: frames <= last as without continuation', all(np.array_equal(C['poses'][n][k], C0['poses'][n][k]) for k in range(k1 + 1)))
chk('C: other object unchanged', all(np.array_equal(C['poses'][m], C0['poses'][m]) for m in oth))
chk('C: continuation summary', ec['continued'] == {'from': k1, 'to': N - 1, 'frames': N - 1 - k1, 'held': 5, 'sec': ec['continued']['sec']})
# D
for back in (0, 6):
    D0 = run(new, tail_gap=True, pl_off=TG, fake2=True, back=back); D = run(new, tail_gap=True, pl_off=TG, fake2=True, back=back, cont=True)
    e1, e2 = D['rec']['events'][:2]; stop = 291 - back
    chk(f'D back={back}: two events, second skipped or empty', len(D['rec']['events']) == 2 and e2['accepted'] == 0)
    chk(f'D back={back}: continuation stops at the second event\'s start', e1['continued']['to'] == stop - 1)
    chk(f'D back={back}: frames from that start keep the no-continuation result', all(np.array_equal(D['poses'][n][k], D0['poses'][n][k]) for k in range(stop, N)))
# E
for kw in (dict(no_hands=True), dict(hg_on=False)):
    E0 = run(old, **kw); E1 = run(new, back=6, cont=True, **kw)
    chk(f'E {kw}: no event, poses equal old', (E1['rec'] is None or not E1['rec']['events']) and same(E0['poses'], E1['poses']))
print('PASS' if ok else 'FAIL')
