"""Film of milestone 9: Gemma's own programs, replayed from their final scenes. Top: with the general step (text_v7, session 1), bottom: examples alone
(text_v7x, session 3), the same scene: the first final scene that the upper program solved. One thread per call.
film10.py motion <task> <cond> <rep> <seed> <dir>;   film10.py draw <dir> <part> <parts>   3 x 2 at 2x speed, 20 fps -> <dir>/six_<part>.mp4"""
import json
import os
import subprocess
import sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import numpy as np                                                         # noqa: E402
TASKS = dict(slidebox='Slide the lid, block out, close it', chest='Open the chest, cube in, shut it', bottle='Cube off, stand the bottle up')
CONDS = ('text_v7', 'text_v7x')
if sys.argv[1] == 'motion':
    import mujoco
    import harness4                                                        # noqa: F401
    import run_trials4 as T4
    import run_trials9 as T9
    import smooth6
    task, cond, rep, seed, out = sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
    d = f'{HERE}/runs/{cond}/gemini__gemma-4-31b-it/{task}/rep{rep}'
    best = json.load(open(f'{d}/state.json'))['best_reply']
    base, Q, arms = smooth6.SmoothRobot, [], []

    def robot(rb, *a, **kw):
        r = base(rb, *a, **kw)
        arms.append(r._arm)
        r._arm.hooks.append(lambda arm: Q.append(arm.d.qpos.copy()))
        return r
    smooth6.SmoothRobot = robot
    T9.KIND = 'smooth'
    T4.CFG.update(task=os.path.abspath(f'{HERE}/../../../sealed/m8_tasks/{task}.py'), program=f'{d}/program_{best}.py', api='v2',
                  time_limit=60, wall_limit=1800, oracle=False)
    r = T9.one(seed)
    old = [x for x in map(json.loads, open(f'{d}/final/trials.jsonl')) if x['seed'] == seed][0]
    a = arms[0]
    mujoco.mj_saveModel(a.m, f'{out}/{task}_{cond}.mjb')
    T = len(Q) * a.ctrl_dt
    np.savez_compressed(f'{out}/{task}_{cond}.npz', q=np.array(Q)[::2], dt=2 * a.ctrl_dt, ok=r['success'], T=T, why=str(r['failure']))
    print(task, cond, 'program', best, seed, r['success'], r['failure'], round(T, 1), 's; same as scored:', (r['success'], r['failure']) == (old['success'], old['failure']))
    os._exit(0)
os.environ['MUJOCO_GL'] = 'egl'
import mujoco                                                              # noqa: E402
import cv2                                                                 # noqa: E402
out, part, parts = sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
S = []
for c in CONDS:
    for k in TASKS:
        m, z = mujoco.MjModel.from_binary_path(f'{out}/{k}_{c}.mjb'), np.load(f'{out}/{k}_{c}.npz')
        S.append((m, mujoco.MjData(m), mujoco.Renderer(m, 420, 560), z['q'], float(z['dt']), float(z['T']), bool(z['ok']), k, c))
times = np.array_split(np.arange(0, max(s[5] for s in S) + 2.0, 2 / 20), parts)[part]
PW, PH, CH = 560, 420, 454
W, HT = 3 * PW + 12, 2 * (40 + CH)
ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{HT}', '-r', '20', '-i', '-', '-c:v',
                       'libx264', '-threads', '1', '-preset', 'veryfast', '-crf', '23', '-pix_fmt', 'yuv420p', f'{out}/six_{part:02d}.mp4'], stdin=subprocess.PIPE)
put = lambda im, s, xy, size, col, w=1: cv2.putText(im, s, xy, cv2.FONT_HERSHEY_SIMPLEX, size, col, w, cv2.LINE_AA)
HEAD = ('Written by Gemma 4 31B, WITH the new step  (simulation, 2x speed)', 'Written by Gemma 4 31B, worked examples ALONE  (same scenes)')
last = [(-1, None)] * len(S)
for t in times:
    pic = np.full((HT, W, 3), 28, np.uint8)
    for j in (0, 1):
        put(pic, HEAD[j], (12, j * (40 + CH) + 28), 0.75, (255, 255, 255), 2)
    for i, (m, d, r, q, dt, T, ok, k, c) in enumerate(S):
        x, y = (i % 3) * (PW + 6), (i // 3) * (40 + CH) + 40
        n = min(int(t / dt), len(q) - 1)
        if last[i][0] != n:
            d.qpos[:] = q[n]
            mujoco.mj_forward(m, d)
            r.update_scene(d, camera='view')
            last[i] = n, r.render()[:, :, ::-1].copy()
        pic[y + 32:y + 32 + PH, x:x + PW] = last[i][1]
        end = t >= T
        put(pic, TASKS[k], (x + 10, y + 22), 0.55, (220, 220, 220), 1)
        s = ('solved' if ok else 'failed') if end else f'{t:4.1f} s'
        put(pic, s, (x + PW - 11 * len(s) - 14, y + 22), 0.6, ((90, 220, 90) if ok else (80, 80, 255)) if end else (220, 220, 220), 2)
    ff.stdin.write(pic.tobytes())
ff.stdin.close()
ff.wait()
os._exit(0)
