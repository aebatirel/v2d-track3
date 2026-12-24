"""Diagnostic (reads the simulator): per phase of the rack task, how far the plate turned and slid in the hand, robot
contacts with rack/table, joint jumps. rack_trace.py <robot> <seed>..."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
robot = sys.argv[1]
run.use_robot(robot, os.environ.get('LIB', 'changed'))
import mujoco, numpy as np
from programs.harness import run_trial
for seed in map(int, sys.argv[2:]):
    rec = []

    class Rec:
        size = (960, 720); inset = None
        def begin(self, m, d, rb):
            m.opt.noslip_iterations = int(os.environ.get('NOSLIP', m.opt.noslip_iterations))
            self.m = m; self.rob = {b for b in range(m.nbody) if m.body(m.body_rootid[b]).name == 'base'}
        def hook(self, rb):
            m, d = self.m, rb.d
            if robot.startswith('ur'):
                R = d.site('attachment_site').xmat.reshape(3, 3) @ np.diag([1, -1, -1.0]); c = (d.body('g_left_pad').xpos + d.body('g_right_pad').xpos) / 2; q = rb.a_des
            else: R = d.body('gripper').xmat.reshape(3, 3); c = d.body('gripper').xpos; q = rb.q_des[:5]
            P = d.body('plate'); hit = set(); held = 0
            for k in d.contact[:d.ncon]:
                b = [m.geom_bodyid[k.geom1], m.geom_bodyid[k.geom2]]; r = [x in self.rob for x in b]
                n = [m.body(x).name for x in b]
                if r[0] != r[1]:
                    o = n[r.index(False)]
                    if o == 'plate': held += 1
                    else: hit.add(n[r.index(True)] + '>' + o)
                elif 'plate' in n: hit.add('plate>' + [x for x in n if x != 'plate'][0]) if n != ['plate', 'plate'] else 0
            ax = P.xmat.reshape(3, 3)[:, 2] @ R
            rec.append((rb.t, np.degrees(np.arctan2(-ax[0], ax[2])), *((P.xpos - c) @ R * 1000), held, hit, q.copy(), P.xpos.copy()))
        def __getattr__(self, k): return lambda *a, **b: None
    res = run_trial('rack', seed, recorder=Rec(), program=os.path.join(run.PARENT, 'programs5', 'rack.py'), strict=True, time_limit=60, diagnostics=False, api='v2')
    ev = [(e['t'], e['ev'] + (':' + e['name'] if e['ev'] == 'gap_step' else '') + (f" lean {e['lean_deg']} zlow {e['z_low_mm']} n {e['n']}" if e['ev'] == 'look_held' and e['found'] else ''))
          for e in res['log']['events'] if e['ev'] in ('pick', 'reorient', 'check_holding', 'look_held', 'gap_step', 'put')]
    print(f'== {seed} {res["failure"] or "OK"}')
    T = np.array([r[0] for r in rec]); i0 = 0
    for t, n in ev:
        i = min(int(np.searchsorted(T, t)), len(rec) - 1)
        seg = rec[i0:i + 1] or [rec[i]]
        dq = max((np.abs(b[7] - a[7]).max() / 0.01 for a, b in zip(seg, seg[1:])), default=0)
        hits = sorted(set().union(*(s[6] for s in seg)) - {'plate>world'})
        r = rec[i]
        print(f'  t {t:5.2f} {n:45s} in hand: turn {r[1]:6.1f} deg, x {r[2]:6.1f} z {r[4]:6.1f}, held {r[5]:2d} | max dq {dq:5.1f} | plate z {r[8][2]*1000:.0f} | {hits}')
        i0 = i
