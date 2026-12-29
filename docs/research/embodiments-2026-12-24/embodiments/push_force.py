"""How hard the robot pushes on the world (diagnosis, reads the simulator): python3 push_force.py <robot> <lib> <task or path.py> <seed0> <n>
Per 10 ms: the net contact force on the robot's moving body, from everything else, what it holds included (a grip's two sides cancel). One line per scene: result, peak (N), peak of the
50 ms average, time over 20 N, self_n: the hardest contact between the arm's own links (N; the fingers' own left out), self_mm: how near they came (from 2026-12-29 on), detour: the joint moves that went round (how, mm sideways while low), and for the hardest moments: when, what touched what, after which logged event."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
robot, lib, task, seed0, n = sys.argv[1:6]
assert 70000 <= int(seed0) < 80000, 'seeds 70000-79999 only (PLAN.md)'
name = os.path.basename(task).replace('.py', '')
prog = task[:-3] + '_prog.py' if task.endswith('.py') else os.path.join(run.PARENT, 'programs5', task + '.py')
run.CFG.update(robot=robot, lib=lib, task=os.path.abspath(task) if task.endswith('.py') else task, program=os.path.abspath(prog), time_limit=60)
run.use_robot(robot, lib); run.use_robot = lambda *a: None
import json
import mujoco, numpy as np, harness4, programs.harness as K
MINE, FING = ('link', 'hand', 'left_finger', 'right_finger'), ('left_finger', 'right_finger')
W, base, OWN = [], {}, dict(n=0.0, mm=50.0, k=0)


def hook(a):
    m, d = a.m, a.d
    if base.get('m') is not m:
        base.update(m=m, mine={b for b in range(m.nbody) if m.body(b).name.startswith(MINE) and m.body(b).name != 'link0'}, f=[m.body(x).id for x in FING])
    mine, fl, fr = base['mine'], *base['f']
    C, on = [], {}
    for i in range(d.ncon):
        c = d.contact[i]; b = int(m.geom_bodyid[c.geom1]), int(m.geom_bodyid[c.geom2])
        if all(x in mine or m.body(x).name == 'link0' for x in b):
            if not all(m.body(x).name in FING + ('hand',) for x in b):
                f = np.zeros(6); mujoco.mj_contactForce(m, d, i, f); OWN['n'] = max(OWN['n'], float(f[0]))
            continue
        f = np.zeros(6); mujoco.mj_contactForce(m, d, i, f); C.append((b, c.frame.reshape(3, 3).T @ f[:3]))
        for x, y in (b, b[::-1]):
            if x in (fl, fr) and f[0] > 0.5: on.setdefault(m.body_rootid[y], set()).add(x)
    held = {r for r, s in on.items() if len(s) == 2 and r != 0}
    ours = lambda b: b in mine                                   # what it holds is not counted in: its weight may stand on the table
    F, who = np.zeros(3), {}
    for (b0, b1), f in C:
        o = ours(b0), ours(b1)
        if o[0] == o[1]: continue
        F += f if o[1] else -f                                   # f acts on the second body
        k = m.body(b0).name + '-' + m.body(b1).name; who[k] = who.get(k, 0) + np.linalg.norm(f)
    OWN['k'] += 1
    if OWN['k'] % 5 == 0 and getattr(a, 'pairs', ()): OWN['mm'] = min(OWN['mm'], 1000 * a.self_room(d.qpos[:len(a.a_des)].copy()))
    W.append((round(a.t, 2), float(np.linalg.norm(F)), max(who, key=who.get) if who else ''))


for h in (harness4, K):
    def mk(B):
        def rb(*a, **k):
            r = B(*a, **k); r._arm.hooks.append(hook); return r
        return rb
    h.Robot = mk(h.Robot)
for s in range(int(seed0), int(seed0) + int(n)):
    W.clear(); OWN.update(n=0.0, mm=50.0, k=0); r = run.one(s); A = np.array([w[1] for w in W] or [0.0]); av = np.convolve(A, np.ones(5) / 5, 'same')
    E = [(e['t'], str(e['ev']) + ':' + str(e.get('name') or e.get('ok') or '')) for e in r['log'].get('events', []) if e['ev'] not in ('look_moving', 'look_still', 'see', 'grip_limit')]
    top, B = [], A.copy()
    while len(top) < 3 and B.max() > 20:
        i = int(B.argmax()); t = W[i][0]; top.append((t, int(B[i]), W[i][2], ([x[1] for x in E if x[0] <= t] or [''])[-1])); B[max(0, i - 50):i + 50] = 0
    print(json.dumps(dict(task=name, seed=s, ok=bool(r['success']), failure=r.get('failure'), error=r.get('error'), peak=round(float(A.max()), 1), peak50=round(float(av.max()), 1), over20_s=round(float((A > 20).sum() * 0.01), 2), self_n=round(OWN['n']), self_mm=round(OWN['mm'], 1), detour=[(e['by'], e.get('sweep_mm')) if e['ev'] == 'joints_round' else 'none' for e in r['log'].get('events', []) if e['ev'] in ('joints_round', 'no_way_round')], top=top)), flush=True)
