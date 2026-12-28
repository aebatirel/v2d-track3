"""The film of one run. python3 film.py <run dir> <layout> <part> <parts> <out dir>; then the parts are joined with ffmpeg.
Big picture: the workshop. Right: the pictures the arm's controller really used, with what it found; the iron from close up. Bottom: the panel from above."""
import json
import subprocess
import sys
import warnings

import cv2
import mujoco
import numpy as np

import scene
warnings.simplefilter('ignore')
run, layout, part, parts, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
Z, E = np.load(f'{run}/run.npz'), np.load(f'{run}/eye.npz')
t, Q, B, NB = Z['t'], Z['q'], Z['beads'], Z['nb']
spec, S = scene.build(layout)
m = spec.compile()
d = mujoco.MjData(m)
m.stat.extent, m.vis.map.znear, m.vis.map.zfar = 2.0, .01 / 2, 40 / 2                                     # finer shadows around the cart
FPS = 30
PROG = 1000 * json.load(open(f'{run}/score.json'))['plan']['speed']
MW, MH, SW, SH, BH = 1390, 860, 530, 397, 220
END = float(t[-1])
first = float(t[np.nonzero(Z['work'])[0][0]])
# film time -> run time: twice real speed while it finds the first seam, then faster
T, sp, x = [], [], 0.0
while x < END:
    v = 2.0 if x < first + 5 else min(6.0, 2.0 + (x - first - 5) * .8)
    T.append(x)
    sp.append(v)
    x += v / FPS
T, sp = np.r_[T, np.full(75, END)], np.r_[sp, np.full(75, 0.0)]
bt = np.array([t[np.searchsorted(NB, i + 1)] if i < NB[-1] else END for i in range(len(B))])              # when each bead was laid
JOIN, BREAKS = 5, np.nonzero(B[:, 2])[0]
BREAKS = BREAKS[BREAKS > 0]
frames = np.array_split(np.arange(len(T)), parts)[part]
rm, rs = mujoco.Renderer(m, MH, MW, max_geom=9000), mujoco.Renderer(m, SH, SW, max_geom=9000)
eye = cv2.VideoCapture(f'{run}/eye.avi')
eye_i, eye_im = -1, None


def beads(sc, now, r=.0024):
    n, old = int(np.searchsorted(bt, now, 'right')), int(np.searchsorted(bt, now - 8, 'right')) // JOIN * JOIN
    P = np.r_[np.arange(0, old, JOIN), np.arange(old, n)]                                        # cold solder in longer pieces (about 2 mm): far fewer to draw
    P = np.unique(np.r_[P, BREAKS[BREAKS < n], BREAKS[BREAKS < n] - 1])
    for a, b, tb in zip(B[P[:-1]], B[P[1:]], bt[P[1:]]):
        if b[2]:
            continue
        g = sc.geoms[sc.ngeom]
        h = np.exp(-(now - tb) / 1.2)                                                            # drawn: it glows, then turns silver
        c = (1 - h) * np.array([.72, .74, .77]) + h * np.array([1., .50, .15])
        mujoco.mjv_initGeom(g, mujoco.mjtGeom.mjGEOM_CAPSULE, np.zeros(3), np.zeros(3), np.eye(3).ravel(), np.array([*c, 1], np.float32))
        mujoco.mjv_connector(g, mujoco.mjtGeom.mjGEOM_CAPSULE, r, np.array([a[0], a[1], scene.TOP - .0006]), np.array([b[0], b[1], scene.TOP - .0006]))
        g.specular, g.shininess, g.emission = .8, .7, .7 * h
        sc.ngeom += 1


def smoke(sc, now, tip, on):
    g0 = np.random.default_rng(3)
    if not on:
        return
    for k in range(9):
        a = (now * .9 + k / 9) % 1.0
        w = g0.uniform(-1, 1, 2)
        p = tip + [.02 * a * np.sin(5 * a + w[0] * 3) - .03 * a, .02 * a * w[1], .004 + .13 * a]
        g = sc.geoms[sc.ngeom]
        mujoco.mjv_initGeom(g, mujoco.mjtGeom.mjGEOM_SPHERE, np.array([.003 + .012 * a] * 3), p, np.eye(3).ravel(), np.array([.95, .95, .97, .16 * (1 - a)], np.float32))
        sc.ngeom += 1


def camera(look, dist, az, el):
    c = mujoco.MjvCamera()
    c.lookat[:], c.distance, c.azimuth, c.elevation = look, dist, az, el
    return c


FONT = cv2.FONT_HERSHEY_DUPLEX


def put(im, s, xy, size=.6, col=(235, 235, 235), w=1):
    cv2.putText(im, s, xy, FONT, size, col, w, cv2.LINE_AA)


def ease(u):
    u = np.clip(u, 0, 1)
    return u * u * (3 - 2 * u)


KEY = [(0.0, 3.0, 142, -24), (.12, 2.25, 134, -31), (.34, 2.1, 112, -36), (.56, 2.0, 68, -35), (.76, 2.2, 122, -33), (.90, 2.6, 118, -34), (.965, 3.5, 92, -50), (1.0, 3.5, 92, -50)]     # share of the film, distance, azimuth, elevation
KX = np.array([k[0] for k in KEY])
SAY = {'start': 'waiting', 'search': 'looking for an open seam', 'approach': 'seam found: going to its start', 'touch': 'touching down, heating', 'solder': 'soldering along the seam', 'lift': 'seam finished: lifting',
       'finished': 'no open seam left'}
ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '1920x1080', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-threads', '1', '-preset', 'medium', '-crf', '20',
                       '-pix_fmt', 'yuv420p', f'{out}/part_{part:02d}.mp4'], stdin=subprocess.PIPE)
PXM = 1880 / (scene.X1 - scene.X0)
mapim = cv2.resize(scene.panel_picture(S, layout)[..., ::-1], (1880, round((scene.Y1 - scene.Y0) * PXM)), interpolation=cv2.INTER_AREA)
cut = slice(round((scene.Y1 - .165) * PXM), round((scene.Y1 + .165) * PXM))
mapim = (mapim[cut] * .55).astype(np.uint8)
to = lambda P: np.c_[(np.atleast_2d(P)[:, 0] - scene.X0) * PXM, (.165 - np.atleast_2d(P)[:, 1]) * PXM]
for S_ in S:
    cv2.polylines(mapim, [np.round(to(S_) * 16).astype(np.int32)], False, (150, 150, 150), 1, cv2.LINE_AA, 4)
for f in frames:
    now = T[f]
    i = min(int(np.searchsorted(t, now)), len(t) - 1)
    d.qpos[:] = Q[i]
    mujoco.mj_forward(m, d)
    tip, base, state = Z['tip'][i], Z['base'][i], str(Z['state'][i])
    if i:                                                                                         # between two records
        u = np.clip((now - t[i - 1]) / max(t[i] - t[i - 1], 1e-6), 0, 1)
    pic = np.full((1080, 1920, 3), 26, np.uint8)
    s = f / (len(T) - 1)
    k = np.clip(np.searchsorted(KX, s, 'right') - 1, 0, len(KEY) - 2)
    u = ease((s - KX[k]) / (KX[k + 1] - KX[k]))
    dist, az, el = [(1 - u) * a + u * b for a, b in zip(KEY[k][1:], KEY[k + 1][1:])]
    w = ease((s - .87) / .09)
    look = (1 - w) * np.array([base[0] + .12, -.24, .62]) + w * np.array([1.65, -.05, .62])
    m.stat.center[:] = [look[0], -.3, .4]
    rm.update_scene(d, camera(look, dist, az, el))
    beads(rm.scene, now, .0036)
    smoke(rm.scene, now, tip, state in ('solder', 'touch') and Z['force'][i] > .4)
    pic[:MH, :MW] = rm.render()[..., ::-1]
    # what the arm sees
    j = int(np.clip(np.searchsorted(E['t'], now, 'right') - 1, 0, len(E['t']) - 1))
    if j != eye_i:
        if j != eye_i + 1:
            eye.set(cv2.CAP_PROP_POS_FRAMES, j)
        ok, eye_im = eye.read()
        eye_i = j
        q = int(np.argmin(np.abs(E['ft'] - E['t'][j])))
        if abs(E['ft'][q] - E['t'][j]) < .01 and str(E['state'][q]) in ('approach', 'touch', 'solder'):
            P = E['path'][E['path'][:, 0] == q][:, 1:]
            if len(P):
                h = E['H'][q] @ np.c_[P, np.ones(len(P))].T
                uv = (h[:2] / h[2]).T
                cv2.polylines(eye_im, [np.round(uv * 16).astype(np.int32)], False, (90, 255, 120), 3, cv2.LINE_AA, 4)
                for a in uv[:: 4]:
                    cv2.circle(eye_im, tuple(int(v) for v in np.round(a)), 4, (90, 255, 120), 1, cv2.LINE_AA)
    x0 = MW
    pic[0:SH, x0:] = cv2.resize(eye_im, (SW, SH), interpolation=cv2.INTER_AREA)
    # the iron from close up
    rs.update_scene(d, camera(tip + [.012, 0, .012], .27, 112 + 14 * np.sin(now / 9), -32))
    beads(rs.scene, now)
    smoke(rs.scene, now, tip, state in ('solder', 'touch') and Z['force'][i] > .4)
    pic[SH + 33:2 * SH + 33, x0:] = rs.render()[..., ::-1]
    cv2.rectangle(pic, (x0, 0), (1920, 30), (26, 26, 26), -1)
    put(pic, "Arm's own camera. Green: the seam it found", (x0 + 10, 21), .55)
    cv2.rectangle(pic, (x0, SH), (1920, SH + 33), (26, 26, 26), -1)
    put(pic, 'The iron, close up', (x0 + 10, SH + 23), .55)
    cv2.line(pic, (MW - 1, 0), (MW - 1, MH), (26, 26, 26), 4)
    # words
    cv2.rectangle(pic, (0, 0), (MW - 3, 44), (26, 26, 26), -1)
    put(pic, 'UR5e on a driving cart finds and solders four seams   (simulation, solder drawn)', (16, 29), .66)
    put(pic, f'{sp[f]:.0f}x speed' if sp[f] else '', (MW - 128, 29), .62, (120, 215, 255))
    n = max(1, i - 25)
    vc = np.linalg.norm(Z['base'][i][:2] - Z['base'][n][:2]) / max(t[i] - t[n], 1e-6) * 1000
    vt = np.linalg.norm(Z['tip'][i][:2] - Z['tip'][max(0, i - 5)][:2]) / max(t[i] - t[max(0, i - 5)], 1e-6) * 1000
    y = MH - 78
    ov = pic[y:MH, :MW - 3].astype(np.float32) * .35
    pic[y:MH, :MW - 3] = ov.astype(np.uint8)
    put(pic, 'CART (own controller)', (16, y + 28), .56, (120, 215, 255))
    put(pic, f'programmed {PROG:.1f} mm/s, now {vc:.1f} mm/s', (16, y + 58), .60)
    put(pic, 'ARM (own controller, not told about cart or seams)', (560, y + 28), .56, (90, 255, 120))
    put(pic, f"{SAY[state]}" + (f'   tip {vt:4.1f} mm/s   push {Z["force"][i]:.1f} N' if state == 'solder' else ''), (560, y + 58), .60)
    # the panel from above
    mp = mapim.copy()
    nb = int(np.searchsorted(bt, now, 'right'))
    if nb > 1:
        uv = np.round(to(B[:nb, :2]) * 16).astype(np.int32)
        for r0 in np.split(uv, np.nonzero(B[:nb, 2])[0]):
            if len(r0) > 1:
                cv2.polylines(mp, [r0], False, (90, 255, 120), 3, cv2.LINE_AA, 4)
    a = to(tip[:2])[0]
    cv2.circle(mp, (int(a[0]), int(np.clip(a[1], 4, mp.shape[0] - 5))), 6, (60, 170, 255), -1, cv2.LINE_AA)
    y0 = MH + 40
    pic[y0:y0 + mp.shape[0], 20:20 + mp.shape[1]] = mp
    put(pic, 'The panel from above.  Green: soldered, as measured in the simulator', (20, MH + 27), .56)
    bx = (base[0] - scene.X0) * PXM + 20
    cv2.rectangle(pic, (int(bx - .46 * PXM), y0 + mp.shape[0] + 6), (int(bx + .46 * PXM), y0 + mp.shape[0] + 22), (120, 215, 255), -1)
    put(pic, 'cart', (int(bx) - 16, y0 + mp.shape[0] + 19), .45, (20, 20, 20))
    if len(sys.argv) > 6:                                                                        # one still: film.py ... <frame>
        cv2.imwrite(f'{out}/still_{f:05d}.png', pic)
        continue
    ff.stdin.write(pic.tobytes())
ff.stdin.close()
ff.wait()
print('part', part, 'of', parts, 'frames', len(frames), 'film', round(len(T) / FPS, 1), 's')
