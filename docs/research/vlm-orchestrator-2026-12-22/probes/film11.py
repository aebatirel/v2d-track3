"""Film of the retry option: the same program in the same scene, option off (top) and on (bottom), library v7.1. One thread per call.
film11.py motion <name> <off|on> <task> <program> <seed> <dir>  (run it from the folder above probes/; <program> under programs_jobs/ runs as jobs)
film11.py draw <dir> <part> <parts> <name> <name> <name>        3 x 2 at 2x speed, 20 fps -> <dir>/retry_<part>.mp4; captions from <dir>/titles.json"""
import json
import os
import subprocess
import sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import numpy as np                                                         # noqa: E402
if sys.argv[1] == 'motion':
    name, mode, task, prog, seed, out = sys.argv[2], sys.argv[3], sys.argv[4], os.path.abspath(sys.argv[5]), int(sys.argv[6]), sys.argv[7]
    import mujoco
    import harness4                                                        # noqa: F401
    sys.path.insert(0, f'{HERE}/v71')
    import lib7
    assert 'v71' in lib7.__file__
    import run_trials4 as T4
    import run_trials9 as T9
    import robot9, smooth6                                                 # noqa: E401
    import run_trials10 as T10
    on = mode == 'on'
    T10.OPT.update(retry=3 if on else 0, check=f'{HERE}/checks/{task}.py' if on else None)
    T10.install()
    T9.ONE4 = T4.one
    base, Q, marks, arms = smooth6.SmoothRobot, [], [], []

    def robot(rb, *a, **kw):
        r = base(rb, *a, **kw)
        arms.append(r)
        r._arm.hooks.append(lambda arm: Q.append(arm.d.qpos.copy()))
        return r
    smooth6.SmoothRobot = robot
    T4.CFG.update(task=os.path.abspath(f'{HERE}/../../../sealed/m8_tasks/{task}.py'), program=prog, api='v2', time_limit=180 if on else 60, wall_limit=1800, oracle=False)
    r = T9.one(seed)
    a = arms[0]._arm
    for e in r['log'].get('events', []):                                   # when the robot noticed a failure
        if e['ev'] == 'retry' and e.get('label') and not e.get('how') or e['ev'] == 'job' and e['phase'] == 'end' and e.get('failed'):
            marks.append((float(e['t']), str(e.get('label') or e.get('failed'))))
    mujoco.mj_saveModel(a.m, f'{out}/{name}_{mode}.mjb')
    np.savez_compressed(f'{out}/{name}_{mode}.npz', q=np.array(Q)[::2], dt=2 * a.ctrl_dt, ok=r['success'], T=len(Q) * a.ctrl_dt, why=str(r['failure']), marks=json.dumps(marks))
    print(name, mode, seed, r['success'], r['failure'], round(len(Q) * a.ctrl_dt, 1), 's', marks)
    os._exit(0)
os.environ['MUJOCO_GL'] = 'egl'
import mujoco                                                              # noqa: E402
import cv2                                                                 # noqa: E402
out, part, parts, names = sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5:8]
TITLE = json.load(open(f'{out}/titles.json'))
S = []
for c in ('off', 'on'):
    for k in names:
        m, z = mujoco.MjModel.from_binary_path(f'{out}/{k}_{c}.mjb'), np.load(f'{out}/{k}_{c}.npz')
        S.append((m, mujoco.MjData(m), mujoco.Renderer(m, 420, 560), z['q'], float(z['dt']), float(z['T']), bool(z['ok']), k, json.loads(str(z['marks']))))
times = np.array_split(np.arange(0, max(s[5] for s in S) + 3.0, 2 / 20), parts)[part]
PW, PH, CH = 560, 420, 454
W, HT = 3 * PW + 12, 2 * (40 + CH)
ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{HT}', '-r', '20', '-i', '-', '-c:v',
                       'libx264', '-threads', '1', '-preset', 'veryfast', '-crf', '23', '-pix_fmt', 'yuv420p', f'{out}/retry_{part:02d}.mp4'], stdin=subprocess.PIPE)
put = lambda im, s, xy, size, col, w=1: cv2.putText(im, s, xy, cv2.FONT_HERSHEY_SIMPLEX, size, col, w, cv2.LINE_AA)
HEAD = ('Retry OFF: it stops, or does not notice  (simulation, 2x speed)', 'Retry ON: same program, same scene, it looks again and goes on')
last = [(-1, None)] * len(S)
for t in times:
    pic = np.full((HT, W, 3), 28, np.uint8)
    for j in (0, 1):
        put(pic, HEAD[j], (12, j * (40 + CH) + 28), 0.75, (255, 255, 255), 2)
    for i, (m, d, r, q, dt, T, ok, k, marks) in enumerate(S):
        x, y = (i % 3) * (PW + 6), (i // 3) * (40 + CH) + 40
        n = min(int(t / dt), len(q) - 1)
        if last[i][0] != n:
            d.qpos[:] = q[n]
            mujoco.mj_forward(m, d)
            r.update_scene(d, camera='view')
            last[i] = n, r.render()[:, :, ::-1].copy()
        pic[y + 32:y + 32 + PH, x:x + PW] = last[i][1]
        end = t >= T
        put(pic, TITLE[k], (x + 10, y + 22), 0.55, (220, 220, 220), 1)
        s = ('solved' if ok else 'failed') if end else f'{t:4.1f} s'
        put(pic, s, (x + PW - 11 * len(s) - 14, y + 22), 0.6, ((90, 220, 90) if ok else (80, 80, 255)) if end else (220, 220, 220), 2)
        if i >= 3 and not end and any(a <= t < a + 5 for a, _ in marks):
            put(pic, 'failure noticed: trying again', (x + 12, y + 32 + PH - 14), 0.65, (60, 200, 255), 2)
    ff.stdin.write(pic.tobytes())
ff.stdin.close()
ff.wait()
os._exit(0)
