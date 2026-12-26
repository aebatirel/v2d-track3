"""The smooth UR5e (or ROB=panda) on several harness4 tasks, side by side at 2x: film_tasks.py <out.mp4> <title>=<task.py>:<seed> ..."""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
run.use_robot(os.environ.get('ROB', 'ur5e_smooth'), os.environ.get('LIB', 'stock'))
import cv2, mujoco, numpy as np, harness4
out, clips = sys.argv[1], []
for a in sys.argv[2:]:
    title, x = a.split('='); path, seed = x.rsplit(':', 1); Q = []

    class Rec:
        size = (960, 720); inset = None
        def begin(self, m, d, rb): pass
        def hook(self, rb):
            if round(rb.t * 100) % 4 == 0: Q.append(np.r_[rb.t, rb.d.qpos])
        def __getattr__(self, k): return lambda *a, **b: None
    r = harness4.run_trial(path, int(seed), path[:-3] + '_prog.py', recorder=Rec(), time_limit=60)
    mod = harness4.task_module(path); m = mod.build(mod.sample_scene(np.random.default_rng(int(seed)), None))
    clips.append((title, np.array(Q), float(r['sim_time_s']), bool(r['success']), m, mujoco.MjData(m), mujoco.Renderer(m, 480, 480)))
cam = mujoco.MjvCamera(); cam.lookat[:] = [0.13, 0, 0.12]; cam.distance, cam.azimuth, cam.elevation = 1.0, 125, -25
fd = out + '.frames'; os.makedirs(fd, exist_ok=True)
for i, t in enumerate(np.arange(0, max(c[2] for c in clips) + 1.5, 2 / 15)):
    P = []
    for title, Q, te, ok, m, d, R in clips:
        d.qpos[:] = Q[np.argmin(np.abs(Q[:, 0] - min(t, te))), 1:]; mujoco.mj_forward(m, d); R.update_scene(d, cam)
        im = cv2.copyMakeBorder(R.render()[:, :, ::-1], 40, 36, 2, 2, cv2.BORDER_CONSTANT, value=(30, 30, 30))
        cv2.putText(im, title, (12, 28), 0, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(im, f'done in {te:.0f} s' if t >= te else f'{t:4.1f} s   2x speed', (12, 545), 0, 0.65, ((90, 220, 90) if ok else (80, 80, 255)) if t >= te else (220, 220, 220), 2, cv2.LINE_AA)
        P.append(im)
    cv2.imwrite(f'{fd}/{i:04d}.jpg', np.hstack(P), [cv2.IMWRITE_JPEG_QUALITY, 92])
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '15', '-i', fd + '/%04d.jpg', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '25', '-movflags', '+faststart', out], check=True)
print('frames', i + 1, [(c[0], c[3]) for c in clips])
