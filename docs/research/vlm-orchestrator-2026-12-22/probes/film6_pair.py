"""Before/after film of one scene: the same program on the kit's robot and on the smooth robot (milestone 6).
film6_pair.py motion <kit|smooth> <task> <program.py> <seed> <out.npz>   replay and save the motion (30 Hz)
film6_pair.py draw <task> <seed> <kit.npz> <smooth.npz> <frame prefix> <part> <parts>   side by side, 2x speed, 15 fps"""
import os
import sys
import types
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
v2, io = types.ModuleType('imageio.v2'), types.ModuleType('imageio')        # the kit's video module wants imageio
io.v2 = v2
sys.modules.update({'imageio': io, 'imageio.v2': v2})
import cv2                                                                 # noqa: E402
import mujoco                                                              # noqa: E402
import numpy as np                                                         # noqa: E402
import harness4 as H                                                       # noqa: E402

if sys.argv[1] == 'motion':
    kind, task, prog, seed, out = sys.argv[2:7]
    end = []
    if kind == 'smooth':
        from smooth6 import SmoothRobot
        H.Robot, load = SmoothRobot, H.load_program

        def load_program(path):
            p = load(path)
            return types.SimpleNamespace(run=lambda r, sk: (p.run(r, sk), object.__getattribute__(r._r, '_r').flush())[0])
        H.load_program = load_program

    class Rec:
        fps, size, title, frames, inset, caption = 30, (960, 720), '', (), None, ''

        def begin(self, m, d, rb):
            self.d, self.t, self.Q = d, 0.0, []

        def camera_frame(self, *a):
            pass

        def hook(self, rb):
            if rb.t + 1e-9 >= self.t:
                self.t += 1 / self.fps
                self.Q.append((rb.t, self.d.qpos.copy()))

        def end(self, res):
            pass
    rec = Rec()
    res = H.run_trial(task, int(seed), prog, recorder=rec, time_limit=60)
    ev = [e['t'] for e in res['log']['events']] if 'log' in res else [rec.Q[-1][0]]
    np.savez(out, t=[q[0] for q in rec.Q], q=np.array([q[1] for q in rec.Q]), ok=res['success'], t_end=max(ev))
    print(kind, res['success'], res['failure'], 'program end', round(max(ev), 1), 's')
else:
    task, seed, a, b, out, part, parts = sys.argv[2:9]
    mod = H.task_module(task)
    m = mod.build(mod.sample_scene(np.random.default_rng(int(seed)), None))
    d, r = mujoco.MjData(m), mujoco.Renderer(m, 480, 640)
    Z = [np.load(a), np.load(b)]
    T = max(float(z['t_end']) for z in Z) + 1.5
    for i, t in enumerate(np.arange(0, T, 2 / 15)):
        if i % int(parts) != int(part):
            continue
        pics = []
        for z, name in zip(Z, ('BEFORE: stops and goes home', 'AFTER: smooth motion')):
            te = float(z['t_end'])
            d.qpos[:] = z['q'][np.argmin(np.abs(z['t'] - min(t, te)))]
            mujoco.mj_forward(m, d)                                   # also places the camera and the lights
            r.update_scene(d, camera='view')
            im = cv2.copyMakeBorder(r.render()[:, :, ::-1], 44, 40, 0, 0, cv2.BORDER_CONSTANT, value=(30, 30, 30))
            cv2.putText(im, name, (12, 31), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
            done = t >= te
            txt = f"done in {te:.1f} s" if done else f"{t:4.1f} s"
            col = ((90, 220, 90) if bool(z['ok']) else (80, 80, 255)) if done else (220, 220, 220)
            cv2.putText(im, txt, (12, 552), cv2.FONT_HERSHEY_SIMPLEX, 0.8, col, 2, cv2.LINE_AA)
            pics.append(im)
        cv2.putText(pics[1], '2x speed', (520, 552), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1, cv2.LINE_AA)
        cv2.imwrite(f'{out}{i:04d}.jpg', np.hstack([pics[0], np.full((564, 6, 3), 90, np.uint8), pics[1]]),
                    [cv2.IMWRITE_JPEG_QUALITY, 93])
