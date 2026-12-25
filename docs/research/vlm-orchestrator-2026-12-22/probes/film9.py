"""Film of the four milestone-8 tasks on library v6.1 (my programs, smooth robot), replayed from scored scenes. One thread per call.
film9.py motion <task> <seed> <suffix> <dir>      replay; saves the model and the motion, and checks it against the score in results/m8new
film9.py draw <dir> <part> <parts> <task> ...     2 x 2 at 2x speed, 20 fps -> <dir>/four_<part>.mp4"""
import json
import os
import subprocess
import sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import numpy as np                                                         # noqa: E402
TITLE = dict(jar='Pour the beads, lid on the jar', slidebox='Slide the lid, block out, close it', chest='Open the chest, cube in, shut it',
             bottle='Cube off, stand the bottle up')
if sys.argv[1] == 'motion':
    import mujoco
    import harness4                                                        # noqa: F401
    import run_trials4 as T4
    import run_trials6 as T6
    import smooth6
    task, seed, suffix, out = sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5]
    base, Q, arms = smooth6.SmoothRobot, [], []

    def robot(rb, *a, **kw):
        r = base(rb, *a, **kw)
        arms.append(r._arm)
        r._arm.hooks.append(lambda arm: Q.append(arm.d.qpos.copy()))
        return r
    smooth6.SmoothRobot = robot
    T6.KIND = 'smooth'
    T4.CFG.update(task=os.path.abspath(f'{HERE}/../../../sealed/m8_tasks/{task}.py'), program=f'{HERE}/programs8/{task}.py', api='v2',
                  time_limit=60, wall_limit=1800, oracle=False)
    r = T6.one(seed)
    old = [x for x in map(json.loads, open(f'{HERE}/results/m8new/{task}_{suffix}/trials.jsonl')) if x['seed'] == seed][0]
    same = r['success'] == old['success'] and r['motion']['motion_s'] == old['motion']['motion_s']
    a = arms[0]
    mujoco.mj_saveModel(a.m, f'{out}/{task}.mjb')
    np.savez_compressed(f'{out}/{task}.npz', q=np.array(Q)[::2], dt=2 * a.ctrl_dt, ok=r['success'], T=r['motion']['motion_s'])
    print(task, seed, r['success'], r['failure'], r['motion']['motion_s'], 's; same as scored:', same, 'ticks', len(Q))
    os._exit(0)
os.environ['MUJOCO_GL'] = 'egl'
import mujoco                                                              # noqa: E402
import cv2                                                                 # noqa: E402
out, part, parts, tasks = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5:]
S = []
for k in tasks:
    m, z = mujoco.MjModel.from_binary_path(f'{out}/{k}.mjb'), np.load(f'{out}/{k}.npz')
    S.append((m, mujoco.MjData(m), mujoco.Renderer(m, 480, 640), z['q'], float(z['dt']), float(z['T']), bool(z['ok'])))
times = np.array_split(np.arange(0, max(s[5] for s in S) + 2.0, 2 / 20), parts)[part]
W, CH = 1286, 530
HT = 44 + 2 * CH
ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{HT}', '-r', '20', '-i', '-', '-c:v',
                       'libx264', '-threads', '1', '-preset', 'veryfast', '-crf', '22', '-pix_fmt', 'yuv420p', f'{out}/four_{part:02d}.mp4'], stdin=subprocess.PIPE)
put = lambda im, s, xy, size, col, w=1: cv2.putText(im, s, xy, cv2.FONT_HERSHEY_SIMPLEX, size, col, w, cv2.LINE_AA)
last = [(-1, None)] * len(S)
for t in times:
    pic = np.full((HT, W, 3), 28, np.uint8)
    put(pic, 'Library v6.1, reference programs, not written by Gemma  (simulation, 2x speed)', (12, 30), 0.75, (255, 255, 255), 2)
    for i, (m, d, r, q, dt, T, ok) in enumerate(S):
        x, y = (i % 2) * 646, 44 + (i // 2) * CH
        n = min(int((min(t, T + 0.5) + 0.3) / dt), len(q) - 1)
        if last[i][0] != n:
            d.qpos[:] = q[n]
            mujoco.mj_forward(m, d)
            r.update_scene(d, camera='view')
            last[i] = n, r.render()[:, :, ::-1].copy()
        pic[y + 34:y + 514, x:x + 640] = last[i][1]
        end = t >= T
        put(pic, TITLE[tasks[i]], (x + 10, y + 24), 0.62, (220, 220, 220), 2)
        s = f'done in {T:.1f} s' if end else f'{t:4.1f} s'
        put(pic, s, (x + 640 - 11 * len(s) - 12, y + 24), 0.62, ((90, 220, 90) if ok else (80, 80, 255)) if end else (220, 220, 220), 2)
    ff.stdin.write(pic.tobytes())
ff.stdin.close()
ff.wait()
os._exit(0)
