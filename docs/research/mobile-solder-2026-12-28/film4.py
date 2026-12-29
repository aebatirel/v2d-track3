"""The same knocks, in a flash, with two arms side by side: python3 film4.py <run of the old arm> <run of the new arm> <layout> <out.mp4> <t t t ...> [--still <seconds after the first knock>]
Left and right are two separate runs of the same panel, same cart, same knocks and flashes. Real speed, then a slower repeat of the second after the knock. Under each picture: the seam from above, drawn from the simulator's truth."""
import subprocess
import sys
import warnings

import cv2
import mujoco
import numpy as np

import scene
from shake import Shake
warnings.simplefilter('ignore')
old, new, layout, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
still = float(sys.argv[sys.argv.index('--still') + 1]) if '--still' in sys.argv else None
part = [int(v) for v in sys.argv[sys.argv.index('--part') + 1].split('/')] if '--part' in sys.argv else None
times = []
for a in sys.argv[5:]:
    if a.startswith('--'):
        break
    times.append(float(a))                                                 # when the knock comes; its slow repeat shows the old arm's worst moment
if part:
    times = times[part[0]:part[0] + 1]
spec, S = scene.build(layout, shake=True)
m = spec.compile()
m.stat.extent, m.vis.map.znear, m.vis.map.zfar, m.vis.quality.shadowsize = 2.0, .01 / 2, 40 / 2, 8192
rough = Shake(m, layout)
W, H, VH, TH, FPS = 1920, 1080, 560, 330, 30
CW = W // 2 - 6
rot = lambda a: np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
FONT = cv2.FONT_HERSHEY_DUPLEX
put = lambda im, s, xy, size=.6, col=(235, 235, 235), w=1: cv2.putText(im, s, xy, FONT, size, col, w, cv2.LINE_AA)
WELD = np.array([1.75, 1.35, .80])


def plate(im, s, xy, size, col, w=2):
    """Words on a dark plate, readable on bright metal."""
    (a, b), _ = cv2.getTextSize(s, FONT, size, w)
    cv2.rectangle(im, (xy[0] - 8, xy[1] - b - 9), (xy[0] + a + 8, xy[1] + 10), (26, 26, 26), -1)
    put(im, s, xy, size, col, w)


class Run:
    def __init__(self, path):
        Z = np.load(path + '/run.npz')
        self.Z = {k: Z[k] for k in Z.files}
        self.d = mujoco.MjData(m)
        self.t, self.B, NB = Z['t'], Z['beads'], Z['nb']
        k = np.minimum(np.searchsorted(NB, np.arange(1, len(self.B) + 1)), len(self.t) - 1)
        self.bt = self.t[k]
        self.cut = (self.B[:, 2] > 0) | (np.diff(self.bt, prepend=-9.0) > .25)      # the iron was up in between: no line there
        tip, b, E, tu = Z['tip'][:, :2], Z['base'][:, :2], Z['est'], Z['turn']
        q = E[:, 2] - tu                                                   # the arm's own map against the room
        self.b, self.E, self.q, self.tip = b, E[:, :2], q, tip
        self.win = {}

    def thinks(self, i, i0):
        """Where the arm believes its tip to be (in the room), if it was right at record i0."""
        R = rot(-self.q[i0])
        return self.tip[i] + R @ (self.E[i] - self.E[i0]) - (self.b[i] - self.b[i0])

    def window(self, tk):
        """Middle and scale of the view from above, so that iron and believed place stay in it all through the scene."""
        if tk not in self.win:
            i0 = int(np.searchsorted(self.t, tk - 3.0))
            P = np.array([p for i in range(int(np.searchsorted(self.t, tk - 2.5)), min(int(np.searchsorted(self.t, tk + 5.0)), len(self.t)), 3) for p in (self.tip[i], self.thinks(i, i0))])
            lo, hi = P.min(0), P.max(0)
            self.win[tk] = (lo + hi) / 2, min(9.5, CW / (1000 * (hi - lo)[0] + 12), TH / (1000 * (hi - lo)[1] + 8))
        return self.win[tk]


RUN = [Run(old), Run(new)]
view = mujoco.Renderer(m, VH, CW, max_geom=6000)


def capsule(sc, a, b, r, rgba, glow=0.0, shine=0.0):
    g = sc.geoms[sc.ngeom]
    mujoco.mjv_initGeom(g, mujoco.mjtGeom.mjGEOM_CAPSULE, np.zeros(3), np.zeros(3), np.eye(3).ravel(), np.array(rgba, np.float32))
    mujoco.mjv_connector(g, mujoco.mjtGeom.mjGEOM_CAPSULE, r, np.asarray(a, float), np.asarray(b, float))
    g.emission, g.specular, g.shininess = glow, shine, shine
    sc.ngeom += 1


def side(R, now, look, tk, slow):
    """One arm: the picture at the iron, and the seam from above."""
    Z, t = R.Z, R.t
    i = min(max(int(np.searchsorted(t, now)), 1), len(t) - 1)
    u = np.clip((now - t[i - 1]) / max(t[i] - t[i - 1], 1e-6), 0, 1)
    d = R.d
    d.qpos[:] = (1 - u) * Z['q'][i - 1].astype(float) + u * Z['q'][i]
    mujoco.mj_normalizeQuat(m, d.qpos)
    mujoco.mj_forward(m, d)
    c = mujoco.MjvCamera()
    c.lookat[:], c.distance, c.azimuth, c.elevation = [look[0], look[1], scene.TOP + .014], .17, 108, -20
    m.stat.center[:] = [look[0], -.3, .4]
    view.update_scene(d, c)
    n = int(np.searchsorted(R.bt, now, 'right'))
    for a, b, tb, new_ in zip(R.B[max(0, n - 260):n - 1], R.B[max(0, n - 260) + 1:n], R.bt[max(0, n - 260) + 1:n], R.cut[max(0, n - 260) + 1:n]):
        if not new_:
            h = np.exp(-(now - tb) / 1.2)
            capsule(view.scene, [a[0], a[1], scene.TOP - .0006], [b[0], b[1], scene.TOP - .0006], .0018, [*((1 - h) * np.array([.72, .74, .77]) + h * np.array([1., .5, .15])), 1], .7 * h, .8)
    im = view.render()[..., ::-1]
    arc = bool(Z['arc'][i])
    if arc:
        fl = np.random.default_rng(int(now * 30)).uniform(.35, 1.0)
        im = np.clip(im.astype(np.float32) * (1 + .22 * fl) + np.array([50, 38, 30]) * fl, 0, 255)
    im = im.astype(np.uint8).copy()
    # from above
    mid, K = R.window(tk)                                                 # pixels per mm
    cx, cy = CW / 2, TH / 2
    to = lambda P: np.c_[(np.atleast_2d(P)[:, 0] - mid[0]) * 1000 * K + cx, cy - (np.atleast_2d(P)[:, 1] - mid[1]) * 1000 * K]
    ip = lambda P: [np.round(to(P) * 16).astype(np.int32)]
    mp = np.full((TH, CW, 3), 46, np.uint8)
    for P in S:
        cv2.polylines(mp, ip(P), False, (30, 30, 30), max(3, round(1.15 * K)), cv2.LINE_AA, 4)
        cv2.polylines(mp, ip(P), False, (150, 150, 150), 1, cv2.LINE_AA, 4)
    if n > 1:
        for r in np.split(np.arange(n), np.nonzero(R.cut[:n])[0]):
            if len(r) > 1:
                cv2.polylines(mp, ip(R.B[r, :2]), False, (120, 220, 130), max(3, round(.63 * K)), cv2.LINE_AA, 4)
    tip = (1 - u) * Z['tip'][i - 1] + u * Z['tip'][i]
    i0 = int(np.searchsorted(t, tk - 3.0))
    # right before the flash arm and truth agree within a few tenths: that is the reference for "believes"
    th = R.thinks(i, i0)
    on = Z['tip'][i][2] < scene.TOP + .0012
    a, b = to(tip[:2])[0], to(th)[0]
    cv2.line(mp, tuple(int(v * 16) for v in a), tuple(int(v * 16) for v in b), (60, 150, 255), 2, cv2.LINE_AA, 4)
    cv2.circle(mp, tuple(int(v * 16) for v in b), 9 * 16, (60, 150, 255), 2, cv2.LINE_AA, 4)
    cv2.circle(mp, tuple(int(v * 16) for v in a), 7 * 16, (255, 255, 255) if on else (150, 120, 90), -1 if on else 2, cv2.LINE_AA, 4)
    bar = 5 if K > 5 else 20
    cv2.line(mp, (CW - 20 - int(bar * K), TH - 18), (CW - 20, TH - 18), (220, 220, 220), 2)
    put(mp, f'{bar} mm', (CW - 20 - int(bar * K), TH - 26), .5)
    err = 1000 * float(Z['err'][i])
    st = str(Z['state'][i])
    word = 'LIFTS' if st == 'hold' and on else {'solder': 'SOLDERS', 'hold': 'IRON UP, WAITS', 'back': 'GOES BACK, TOUCHES DOWN', 'touch': 'TOUCHES DOWN', 'approach': 'GOES TO THE SEAM', 'search': 'LOOKS FOR THE SEAM', 'lift': 'SEAM FINISHED', 'start': '', 'finished': 'FINISHED'}[st]
    if on and err > 2.0 and st in ('solder', 'hold', 'back'):
        cv2.rectangle(im, (0, 0), (CW - 1, VH - 1), (60, 60, 255), 6)
        plate(im, f'ON THE METAL {err:.0f} mm BESIDE THE SEAM', (18, 88), .85, (110, 110, 255))
    if word:
        plate(im, word, (18, 44), .85, (90, 255, 120) if st == 'solder' else (120, 215, 255))
    far = 1000 * float(np.linalg.norm(th - Z['tip'][i][:2]))
    if not on and far > 10 and st in ('hold', 'back'):
        plate(im, f'WRONG ABOUT ITS PLACE BY {far:.0f} mm, IRON IN THE AIR', (18, 88), .85, (60, 165, 255))
    return im, mp, arc


def frame(tk, now, slow, looks):
    pic = np.full((H, W, 3), 26, np.uint8)
    put(pic, 'The same knock during a flash, two arms   (simulation, two runs)', (18, 36), .85)
    put(pic, 'REAL SPEED' if slow == 1 else 'ONCE MORE, 4x SLOWER', (W - 390, 36), .75, (120, 215, 255), 2)
    for k, (R, name) in enumerate(zip(RUN, ('BEFORE: arm of 28 December', 'NOW: knows how unsure it is'))):
        x = k * (W // 2 + 6)
        im, mp, arc = side(R, now, looks[k], tk, slow)
        put(pic, name, (x + 18, 84), .8, (235, 235, 235), 2)
        pic[100:100 + VH, x:x + CW] = im
        pic[100 + VH + 44:100 + VH + 44 + TH, x:x + CW] = mp
        put(pic, 'From above. White: iron on the metal. Orange: where the arm believes it is', (x + 14, 100 + VH + 29), .55)
    if tk - .05 <= now < tk + 1.0:
        put(pic, 'KNOCK', (1080, 38), 1.0, (90, 90, 255), 3)
    if arc:
        put(pic, 'FLASH: camera blind', (W // 2 + 560, 84), .7, (255, 235, 200), 2)
    put(pic, f'Panel {layout}, {now:6.2f} s', (18, H - 14), .55, (170, 170, 170))
    return pic


def looks(tk):
    r = []
    for R in RUN:
        i = int(np.searchsorted(R.t, tk))
        r.append(R.tip[max(i, 0)].copy())
    return r


if still is not None:
    cv2.imwrite(out, frame(times[0], times[0] + still, 1, looks(times[0])))
    sys.exit()
ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-threads', '1', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
for tk in times:
    L = looks(tk)
    for x in np.arange(tk - 2.5, tk + 5.0, 1 / FPS):
        ff.stdin.write(frame(tk, x, 1, L).tobytes())
    R = RUN[0]
    w = R.Z['work'] & (R.t > tk) & (R.t < tk + 4.5)
    tw = float(R.t[np.argmax(np.where(w, R.Z['err'], 0))])
    for x in np.arange(tw - .8, tw + .8, .25 / FPS):
        ff.stdin.write(frame(tk, x, 4, L).tobytes())
ff.stdin.close()
ff.wait()
