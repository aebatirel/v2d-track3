"""Before/after film of one scene (the parent's film6_pair.py idea): film_pair.py <task> <seed> <out.mp4 or .webm>
Replays both robots, then draws them side by side at 2x speed."""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
task, seed, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
if len(sys.argv) > 4:                                            # replay one robot, save its motion
    import run
    run.use_robot(sys.argv[4], os.environ.get('LIB', 'stock'))
    import harness4, programs.harness as K
    Q, made = [], []

    class Rec:
        size = (960, 720); inset = None
        def begin(self, m, d, rb): pass
        def hook(self, rb):
            if round(rb.t * 100) % 4 == 0: Q.append(np.r_[rb.t, rb.d.qpos])
        def __getattr__(self, k): return lambda *a, **b: None
    end = {}
    for h in (harness4, K):
        load, Base = K.load_program if h is K else h.load_program, h.Robot

        def wrap(path, load=load):
            p = load(path)

            class P:
                @staticmethod
                def run(rp, sk, **kw):
                    x = p.run(rp, sk, **kw); getattr(made[0], 'flush', lambda: None)(); end['t'] = made[0]._arm.t; return x
            return P

        def robot(*a, Base=Base, **kw): made.append(Base(*a, **kw)); return made[-1]
        h.load_program, h.Robot = wrap, robot
    prog = os.path.join(run.PARENT, 'programs5', task + '.py')
    if task in run.KIT_TASKS:
        r = K.run_trial(task, seed, recorder=Rec(), program=prog, strict=True, time_limit=60, diagnostics=False, api='v2')
    else:
        r = harness4.run_trial(os.path.join(run.SEALED, task + '.py'), seed, prog, recorder=Rec(), time_limit=60)
    np.savez(out, q=np.array(Q), end=end['t'], ok=bool(r['success']))
    print(sys.argv[4], r['success'], end['t'])
    sys.exit()
for r in ('ur5e', 'ur5e_smooth'):
    subprocess.run([sys.executable, __file__, task, str(seed), f'{out}.{r}.npz', r], check=True, stderr=subprocess.DEVNULL)
import run
run.use_robot('ur5e')
import cv2, mujoco
if task in run.KIT_TASKS:
    import importlib; mod = importlib.import_module('sim.' + task)
else:
    import harness4; mod = harness4.task_module(os.path.join(run.SEALED, task + '.py'))
m = mod.build(mod.sample_scene(np.random.default_rng(seed), None))
d, R = mujoco.MjData(m), mujoco.Renderer(m, 480, 640)
Z = [np.load(f'{out}.{r}.npz') for r in ('ur5e', 'ur5e_smooth')]
cam = mujoco.MjvCamera(); cam.lookat[:] = [0.08, 0, 0.16]; cam.distance, cam.azimuth, cam.elevation = 1.15, 125, -22
fd = out + '.frames'; os.makedirs(fd, exist_ok=True)
for i, t in enumerate(np.arange(0, max(float(z['end']) for z in Z) + 2, 2 / 15)):
    pics = []
    for z, name in zip(Z, ('BEFORE: stop and go', 'AFTER: smooth motion')):
        te, q = float(z['end']), z['q']
        d.qpos[:] = q[np.argmin(np.abs(q[:, 0] - min(t, te))), 1:]
        mujoco.mj_forward(m, d); R.update_scene(d, cam)
        im = cv2.copyMakeBorder(R.render()[:, :, ::-1], 44, 40, 0, 0, cv2.BORDER_CONSTANT, value=(30, 30, 30))
        cv2.putText(im, name, (12, 31), 0, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(im, f'done in {te:.1f} s' if t >= te else f'{t:4.1f} s', (12, 553), 0, 0.8,
                    ((90, 220, 90) if z['ok'] else (80, 80, 255)) if t >= te else (220, 220, 220), 2, cv2.LINE_AA)
        pics.append(im)
    cv2.putText(pics[1], '2x speed', (530, 553), 0, 0.6, (200, 200, 200), 1, cv2.LINE_AA)
    cv2.imwrite(f'{fd}/{i:04d}.jpg', np.hstack([pics[0], np.full((564, 6, 3), 90, np.uint8), pics[1]]), [cv2.IMWRITE_JPEG_QUALITY, 92])
print('frames', i + 1)
