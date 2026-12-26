"""The rack task on film, two scenes side by side at 2x: python3 film_rack.py <robot> <lib> <out.mp4> <seed> <seed>"""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run
robot, lib, out = sys.argv[1:4]
run.CFG.update(robot=robot, lib=lib, task='rack', program=os.path.join(run.PARENT, 'programs5/rack.py'), time_limit=60)
run.use_robot(robot, lib); run.use_robot = lambda *a: None
import cv2, mujoco, numpy as np, programs.harness as K
B, clips = K.Robot, []
for seed in sys.argv[4:]:
    Q, M = [], []

    def hook(a):
        if not M: M.append(a.m)
        if round(a.t * 100) % 8 == 0: Q.append(np.r_[a.t, a.d.qpos])

    def rb(*a, **k):
        r = B(*a, **k); r._arm.hooks.append(hook); return r
    K.Robot = rb; r = run.one(int(seed)); m = M[0]
    clips.append((f'Scene {seed}', np.array(Q), bool(r['success']), m, mujoco.MjData(m), mujoco.Renderer(m, 480, 560)))
cam = mujoco.MjvCamera(); cam.lookat[:] = [0.2, 0.0, 0.09]; cam.distance, cam.azimuth, cam.elevation = 0.75, 100, -18
fd = out + '.frames'; os.makedirs(fd, exist_ok=True)
for i, t in enumerate(np.arange(0, max(c[1][-1, 0] for c in clips) + 1.5, 2 / 12.5)):
    P = []
    for title, Q, ok, m, d, R in clips:
        end = Q[-1, 0]; d.qpos[:] = Q[np.argmin(np.abs(Q[:, 0] - min(t, end))), 1:]; mujoco.mj_forward(m, d); R.update_scene(d, cam)
        im = cv2.copyMakeBorder(R.render()[:, :, ::-1], 40, 36, 2, 2, cv2.BORDER_CONSTANT, value=(30, 30, 30))
        cv2.putText(im, title, (12, 28), 0, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(im, f'done in {end:.0f} s' if t >= end else f'{t:4.1f} s   2x speed', (12, 545), 0, 0.65, ((90, 220, 90) if ok else (80, 80, 255)) if t >= end else (220, 220, 220), 2, cv2.LINE_AA)
        P.append(im)
    cv2.imwrite(f'{fd}/{i:04d}.jpg', np.hstack(P), [cv2.IMWRITE_JPEG_QUALITY, 92])
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', '12.5', '-i', fd + '/%04d.jpg', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '24', '-movflags', '+faststart', out], check=True)
print('frames', i + 1, [(c[0], c[2]) for c in clips])
