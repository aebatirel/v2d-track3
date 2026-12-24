"""Before/after film of all eight tasks, from the runner that scored them (run_trials6.py). One thread per call.
film7.py motion <kit|smooth> <task> <seed> <dir>       replay; saves the model, the motion (every tick) and the score
film7.py draw <task> <seed> <dir> <part> <parts>       side by side at 2x speed, 20 fps -> <dir>/<task>_<part>.mp4
film7.py cams <task> <dir>                             cameras of the scene"""
import os
import subprocess
import sys
os.nice(19)
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import numpy as np                                                         # noqa: E402
TITLE = dict(tower='Block stacking', drawer='Drawer', sorter='Sorting', rack='Plate into rack', mug='Mug onto tray', lid='Pot lid',
             slot='Crossed boards', pour='Pouring')
what = sys.argv[1]
if what == 'motion':
    import mujoco
    import harness4                                                        # noqa: F401
    import actions
    import run_trials4 as T4
    import run_trials6 as T6
    import smooth6
    kind, task, seed, out = sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
    base = smooth6.SmoothRobot if kind == 'smooth' else actions.Robot
    Q, arms = [], []

    def robot(rb, *a, **kw):
        r = base(rb, *a, **kw)
        arms.append(r._arm)
        r._arm.hooks.append(lambda arm: Q.append(arm.d.qpos.copy()))
        return r
    actions.Robot = smooth6.SmoothRobot = robot
    sealed = os.path.abspath(f'{HERE}/../../../sealed/m4_tasks/{task}.py')
    T6.KIND = kind
    T4.CFG.update(task=sealed if os.path.exists(sealed) else 'kit:' + task, program=f'{HERE}/programs5/{task}.py', api='v2',
                  time_limit=60, wall_limit=1800, oracle=False)
    r = T6.one(seed)
    old = [x for x in map(__import__('json').loads, open(f'{HERE}/results/m6/{task}_{kind}_fresh1/trials.jsonl')) if x['seed'] == seed][0]
    same = r['success'] == old['success'] and r['motion']['motion_s'] == old['motion']['motion_s']
    a = arms[0]
    mujoco.mj_saveModel(a.m, f'{out}/{task}_{kind}.mjb')
    np.savez_compressed(f'{out}/{task}_{kind}.npz', q=np.array(Q)[::2], dt=2 * a.ctrl_dt, ok=r['success'], T=r['motion']['motion_s'])
    print(task, kind, seed, r['success'], r['motion']['motion_s'], 's; same as scored:', same, 'ticks', len(Q))
    os._exit(0)
os.environ['MUJOCO_GL'] = 'egl'
import mujoco                                                              # noqa: E402
if what == 'cams':
    m = mujoco.MjModel.from_binary_path(f'{sys.argv[3]}/{sys.argv[2]}_kit.mjb')
    print(sys.argv[2], [m.camera(i).name for i in range(m.ncam)], m.vis.global_.offwidth, m.vis.global_.offheight)
    os._exit(0)
import cv2                                                                 # noqa: E402
task, seed, out, part, parts = sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), int(sys.argv[6])
S = []
for k in ('kit', 'smooth'):
    m, z = mujoco.MjModel.from_binary_path(f'{out}/{task}_{k}.mjb'), np.load(f'{out}/{task}_{k}.npz')
    S.append((m, mujoco.MjData(m), mujoco.Renderer(m, 480, 640), z['q'], float(z['dt']), float(z['T']), bool(z['ok'])))
times = np.arange(0, max(s[5] for s in S) + 2.0, 2 / 20)
times = np.array_split(times, parts)[part]
W, HT = 1286, 600
ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{HT}', '-r', '20', '-i', '-', '-c:v',
                       'libx264', '-threads', '1', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', f'{out}/{task}_{part:02d}.mp4'], stdin=subprocess.PIPE)
put = lambda im, s, xy, size, col, w=1: cv2.putText(im, s, xy, cv2.FONT_HERSHEY_SIMPLEX, size, col, w, cv2.LINE_AA)
last = [(-1, None), (-1, None)]
for t in times:
    pic = np.full((HT, W, 3), 28, np.uint8)
    put(pic, f'{TITLE[task]}  (simulation, 2x speed)', (12, 30), 0.8, (255, 255, 255), 2)
    for i, (m, d, r, q, dt, T, ok) in enumerate(S):
        x = i * 646
        n = min(int((min(t, T + 0.5) + 0.3) / dt), len(q) - 1)              # the program starts 0.3 s in
        if last[i][0] != n:                                              # nothing moves after the end: keep the picture
            d.qpos[:] = q[n]
            mujoco.mj_forward(m, d)
            r.update_scene(d, camera='view')
            last[i] = n, r.render()[:, :, ::-1].copy()
        pic[80:560, x:x + 640] = last[i][1]
        put(pic, ('OLD MOTION', 'SMOOTH MOTION')[i], (x + 12, 68), 0.65, (200, 200, 200), 2)
        end = t >= T
        put(pic, f'done in {T:.1f} s' if end else f'{t:4.1f} s', (x + 12, 588), 0.75, ((90, 220, 90) if ok else (80, 80, 255)) if end else (220, 220, 220), 2)
    ff.stdin.write(pic.tobytes())
ff.stdin.close()
ff.wait()
os._exit(0)
