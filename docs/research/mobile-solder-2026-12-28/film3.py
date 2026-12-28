"""The film of a run on the rough cart in harsh light. As film2.py, plus: at the pauses a cut to a still camera right at the iron (real speed), the laser ring as red dots, flashes and sparks, and which sense counts at the moment.
python3 film3.py <run dir> <layout> <part> <parts> <out dir>; then the parts are joined with ffmpeg (FILM=film3.py bash film.sh ...).
Flashes and sparks in the big picture are drawn; what they do to the arm's camera is in the picture on the right, exactly as the arm got it."""
import json
import subprocess
import sys
import warnings

import cv2
import mujoco
import numpy as np
from scipy.ndimage import uniform_filter1d

import scene
from laser import RING
from light import Light
from shake import Shake
from stats import ride
warnings.simplefilter('ignore')
run, layout, part, parts, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
Z, E = np.load(f'{run}/run.npz'), np.load(f'{run}/eye.npz')
t, Q, B, NB = Z['t'], Z['q'], Z['beads'], Z['nb']
spec, S = scene.build(layout, shake=True)
m = spec.compile()
d = mujoco.MjData(m)
m.stat.extent, m.vis.map.znear, m.vis.map.zfar = 2.0, .01 / 2, 40 / 2                                     # finer shadows around the cart
FPS = 30
PROG = 1000 * json.load(open(f'{run}/score.json'))['plan']['speed']
MW, MH, SW, SH, BH = 1390, 860, 530, 397, 220
END = float(t[-1])
first = float(t[np.nonzero(Z['work'])[0][0]])
rough = Shake(m, layout)                                                                               # for the film only: when and where something hit the cart
RIDE = np.linalg.norm(ride(Z)[:, :2], axis=1)                                                        # sideways and ahead, as the tip's error
RIDE[t < 2] = 0
# the pauses to be shown at real speed: the hardest ones, at least 14 s apart
LI = Light(layout, size=float(json.load(open(f'{run}/score.json'))['light']))
PA = [p for p in Z['pauses'] if np.isfinite(p[3]) and 6 < p[0] < END - 3]
JOLT = []
for p in sorted(PA, key=lambda p: -RIDE[(t > p[0] - .5) & (t < p[0] + .5)].max()):
    if all(abs(p[0] - q[0]) > 14 for q in JOLT) and p[3] - p[0] < 4 and len(JOLT) < 7:
        JOLT.append((float(p[0]), float(p[3]), 1000 * float(p[1] - p[2])))
JOLT = sorted(JOLT)
FL = sorted([a for a in LI.arcs if a[0] < END - 5 and a[1] > .8 and all(not q[0] - 6 < a[0] < q[1] + 4 for q in JOLT)], key=lambda a: -a[1])[:4]


def close(x):
    """1 near a pause (real speed, close view), 0 far from it."""
    return max([float(np.clip((x - q[0] + 1.9) / .9, 0, 1) * np.clip((q[1] + 2.0 - x) / .9, 0, 1)) for q in JOLT], default=0.0)


def flash(x):
    """1 during a long burst of arc light: 2 x speed."""
    return max([float(np.clip((x - a + 1.5) / 1.0, 0, 1) * np.clip((a + D + 1.5 - x) / 1.0, 0, 1)) for a, D in FL], default=0.0)


# film time -> run time: twice real speed while it finds the first seam, then faster, real speed at the jolts
T, sp, CL, x = [], [], [], 0.0
while x < END:
    v = 2.0 if x < first + 4 else min(8.0, 2.0 + (x - first - 4) * .8)
    c = close(x)
    c2 = flash(x)
    v = v * (1 - c2) + min(v, 2.0) * c2
    v = v * (1 - c) + 1.0 * c
    T.append(x)
    sp.append(v)
    CL.append(c)
    x += v / FPS
T, sp, CL = np.r_[T, np.full(75, END)], np.r_[sp, np.full(75, 0.0)], np.r_[CL, np.zeros(75)]
BASE = uniform_filter1d(Z['base'], 100, axis=0)                                                       # the camera goes along smoothly, so that the shake can be seen
bt = np.array([t[np.searchsorted(NB, i + 1)] if i < NB[-1] else END for i in range(len(B))])              # when each bead was laid
JOIN, BREAKS = 5, np.nonzero(B[:, 2])[0]
BREAKS = BREAKS[BREAKS > 0]
frames = np.array_split(np.arange(len(T)), parts)[part]
if len(sys.argv) > 6:
    print('pauses shown', [(round(a, 1), round(b, 1)) for a, b, _ in JOLT], 'flashes', FL, 'film', round(len(T) / FPS), 's', flush=True)
    frames = [int(np.argmin(np.abs(T[:-75] - float(a)))) for a in sys.argv[6].split(',')]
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


def smoke(sc, now, tip, on, n=9, big=1.0, thick=.16):
    g0 = np.random.default_rng(3)
    if not on:
        return
    for k in range(n):
        a = (now * .9 + k / n) % 1.0
        w = g0.uniform(-1, 1, 2)
        p = tip + [.02 * a * np.sin(5 * a + w[0] * 3) - .03 * a, .02 * a * w[1], .004 + .13 * a]
        g = sc.geoms[sc.ngeom]
        mujoco.mjv_initGeom(g, mujoco.mjtGeom.mjGEOM_SPHERE, np.array([(.003 + .012 * a) * big] * 3), p, np.eye(3).ravel(), np.array([.95, .95, .97, thick * (1 - a)], np.float32))
        sc.ngeom += 1


def drawn(sc, a, b, r, rgba, glow=1.0):
    g = sc.geoms[sc.ngeom]
    mujoco.mjv_initGeom(g, mujoco.mjtGeom.mjGEOM_CAPSULE, np.zeros(3), np.zeros(3), np.eye(3).ravel(), np.array(rgba, np.float32))
    mujoco.mjv_connector(g, mujoco.mjtGeom.mjGEOM_CAPSULE, r, np.asarray(a, float), np.asarray(b, float))
    g.emission = glow
    sc.ngeom += 1


def ring(sc, tip):
    """The laser's spots on the metal."""
    for q in np.linspace(-np.pi * .85, np.pi * .85, 44):
        p = np.array([tip[0] + RING * np.cos(q), tip[1] + RING * np.sin(q), scene.TOP + .0003])
        drawn(sc, p, p + [.0002, 0, 0], .00075, [1, .08, .08, 1])


def sparks(sc, now, at, n, speed, r, life, seed):
    """Glowing drops on their way, thrown out at a steady rate."""
    for k in range(n):
        c = np.floor(now / life + k / n)
        a = (now / life + k / n - c) * life
        g0 = np.random.default_rng(int(1000 * seed + 97 * c + k))
        v = np.array([*g0.normal(0, .5, 2), abs(g0.normal(.55, .35))]) * speed * g0.uniform(.4, 1)
        f_ = lambda x: at + v * x - np.array([0, 0, 4.9]) * x * x
        drawn(sc, f_(a), f_(max(0, a - .018)), r, [1, .82 - .4 * a / life, .35 * (1 - a / life), 1])


WELD = np.array([1.75, 1.35, .80])                                                                # somebody welds behind the panel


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


def arrow(sc, p, e):
    g = sc.geoms[sc.ngeom]
    mujoco.mjv_initGeom(g, mujoco.mjtGeom.mjGEOM_ARROW, np.zeros(3), np.zeros(3), np.eye(3).ravel(), np.array([1., .25, .15, 1], np.float32))
    mujoco.mjv_connector(g, mujoco.mjtGeom.mjGEOM_ARROW, .014, p - .30 * e, p - .03 * e)
    g.emission = .5
    sc.ngeom += 1


KEY = [(0.0, 3.0, 142, -24), (.12, 2.25, 134, -31), (.34, 2.1, 112, -36), (.56, 2.0, 68, -35), (.76, 2.2, 122, -33), (.90, 2.6, 118, -34), (.965, 3.5, 92, -50), (1.0, 3.5, 92, -50)]     # share of the film, distance, azimuth, elevation
KX = np.array([k[0] for k in KEY])
SAY = {'start': 'waiting', 'search': 'looking for an open seam', 'approach': 'seam found: going to its start', 'touch': 'touching down, heating', 'solder': 'soldering along the seam', 'lift': 'seam finished: lifting', 'hold': 'PAUSE: iron up, waits until it is calm', 'back': 'goes back and touches down again',
       'finished': 'no open seam left'}
ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', '1920x1080', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-threads', '1', '-preset', 'medium', '-crf', '20',
                       '-pix_fmt', 'yuv420p', f'{out}/part_{part:02d}.mp4'], stdin=subprocess.PIPE)
PXM = 1340 / (scene.X1 - scene.X0)
mapim = cv2.resize(scene.panel_picture(S, layout)[..., ::-1], (1340, round((scene.Y1 - scene.Y0) * PXM)), interpolation=cv2.INTER_AREA)
cut = slice(round((scene.Y1 - .165) * PXM), round((scene.Y1 + .165) * PXM))
mapim = (mapim[cut] * .55).astype(np.uint8)
to = lambda P: np.c_[(np.atleast_2d(P)[:, 0] - scene.X0) * PXM, (.165 - np.atleast_2d(P)[:, 1]) * PXM]
for S_ in S:
    cv2.polylines(mapim, [np.round(to(S_) * 16).astype(np.int32)], False, (150, 150, 150), 1, cv2.LINE_AA, 4)
GY, GX = np.mgrid[0:MH, 0:MW].astype(np.float32)
for f in frames:
    now = T[f]
    i = min(int(np.searchsorted(t, now)), len(t) - 1)
    u = np.clip((now - t[i - 1]) / max(t[i] - t[i - 1], 1e-6), 0, 1) if i else 1.0              # between two records
    mix = lambda a: (1 - u) * a[max(i - 1, 0)].astype(float) + u * a[i]
    d.qpos[:] = mix(Q)
    mujoco.mj_normalizeQuat(m, d.qpos)
    mujoco.mj_forward(m, d)
    tip, base, state = mix(Z['tip']), mix(BASE), str(Z['state'][i])
    pic = np.full((1080, 1920, 3), 26, np.uint8)
    s = f / (len(T) - 1)
    k = np.clip(np.searchsorted(KX, s, 'right') - 1, 0, len(KEY) - 2)
    u = ease((s - KX[k]) / (KX[k + 1] - KX[k]))
    dist, az, el = [(1 - u) * a + u * b for a, b in zip(KEY[k][1:], KEY[k + 1][1:])]
    w = ease((s - .87) / .09)
    look = (1 - w) * np.array([base[0] + .12, -.24, .62]) + w * np.array([1.65, -.05, .62])
    cl = CL[f]
    q0 = min(JOLT, key=lambda a: abs(a[0] - now)) if JOLT else (0, 0, 0)
    if cl > .5:                                                                                   # a cut to a camera that stands still in the room, close to the cart
        q = min(JOLT, key=lambda a: abs(a[0] - now))
        b0 = BASE[int(np.searchsorted(t, q[0]))]
        side = (np.array([b0[0] - .10, b0[1] - .05, .74]), .62, 118, -12)
        x_ = Z['tip'][int(np.searchsorted(t, q[0]))]
        look, dist, az, el = np.array([x_[0] - .002, x_[1], scene.TOP + .022]), .20, 108, -17
    m.stat.center[:] = [look[0], -.3, .4]
    arc = LI.arc(now)
    fl = np.random.default_rng(f).uniform(.35, 1.0) if arc else 0.0
    rm.update_scene(d, camera(look, dist, az, el))
    beads(rm.scene, now, .0036 if cl <= .5 else .0022)
    smoke(rm.scene, now, tip, cl <= .5 and state in ('solder', 'touch') and Z['force'][i] > .4)
    if state not in ('start', 'finished') and tip[2] < scene.TOP + .03:
        ring(rm.scene, tip)
    if state in ('solder', 'touch') and Z['force'][i] > .4:
        sparks(rm.scene, now, np.array([tip[0], tip[1], scene.TOP + .001]), 3, .5, .0004 if cl > .5 else .0012, .16, 1)
    if arc:
        sparks(rm.scene, now, WELD, 60, 2.2, .004, .7, 2)
        drawn(rm.scene, WELD, WELD + [.001, 0, 0], .03, [.9, .95, 1, 1])
    else:
        drawn(rm.scene, WELD, WELD + [.001, 0, 0], .008, [1, .45, .2, 1])
    arrows = []
    say = ''
    for t0, D, F, at in rough.knocks:                                                             # an arrow where something hits the cart
        if t0 - .1 <= now < t0 + .7:
            R = d.xmat[rough.cart].reshape(3, 3)
            p, e = d.xpos[rough.cart] + R @ (at * [1, 1, .72]), F / np.linalg.norm(F)
            arrows.append((p, e))
            arrow(rm.scene, p, e)
        if t0 - .1 <= now < t0 + 1.2:
            say = 'KNOCK'
    for t0, wheels in rough.hitches:
        if t0 <= now < t0 + 1.0 and not say:
            say = 'WHEELS STICK, THEN JUMP' if len(wheels) == 2 else 'ONE SIDE STICKS, THEN JUMPS'
    big = rm.render()[..., ::-1]
    if arc:                                                                                    # the flash: everything brighter and bluish, and a glow around the arc itself
        big = big.astype(np.float32) * (1 + .55 * fl) + np.array([70, 55, 45]) * fl
        c3 = rm.scene.camera[0]
        fw, up = np.array(c3.forward), np.array(c3.up)
        v = WELD - np.array(c3.pos)
        z_ = v @ fw
        if z_ > .1:
            k_ = MH / 2 / np.tan(np.radians(m.vis.global_.fovy / 2)) / z_
            u0, v0 = MW / 2 + k_ * (v @ np.cross(fw, up)), MH / 2 - k_ * (v @ up)
            r2 = (GX - u0) ** 2 + (GY - v0) ** 2
            big += (fl * (330 * np.exp(-r2 / (2 * 45.0 ** 2)) + 150 * np.exp(-r2 / (2 * 190.0 ** 2))))[..., None] * np.array([1.0, .93, .85], np.float32)
        big = np.clip(big, 0, 255).astype(np.uint8)
    pic[:MH, :MW] = big
    # what the arm sees
    j = int(np.clip(np.searchsorted(E['t'], now, 'right') - 1, 0, len(E['t']) - 1))
    if j != eye_i:
        if j != eye_i + 1:
            eye.set(cv2.CAP_PROP_POS_FRAMES, j)
        ok, eye_im = eye.read()
        eye_i = j
        q = int(np.argmin(np.abs(E['ft'] - E['t'][j])))
        if abs(E['ft'][q] - E['t'][j]) < .01 and str(E['state'][q]) in ('approach', 'touch', 'solder', 'hold', 'back'):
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
    rs.update_scene(d, camera(tip + [.012, 0, .012], .27, 112 + 14 * np.sin(now / 9), -32) if cl <= .5 else camera(*side))
    for a_ in arrows:
        arrow(rs.scene, *a_)
    beads(rs.scene, now)
    if state not in ('start', 'finished') and tip[2] < scene.TOP + .03:
        ring(rs.scene, tip)
    smoke(rs.scene, now, tip, state in ('solder', 'touch') and Z['force'][i] > .4, 70, .55, .035)                              # close up: many small, thin puffs instead of balls
    pic[SH + 33:2 * SH + 33, x0:] = rs.render()[..., ::-1]
    cv2.rectangle(pic, (x0, 0), (1920, 30), (26, 26, 26), -1)
    put(pic, "Arm's own camera, as it gets it. Green: seam found", (x0 + 10, 21), .55)
    cv2.rectangle(pic, (x0, SH), (1920, SH + 33), (26, 26, 26), -1)
    put(pic, 'The iron, close up. Red: laser ring' if cl <= .5 else 'The cart (still camera)', (x0 + 10, SH + 23), .55)
    cv2.line(pic, (MW - 1, 0), (MW - 1, MH), (26, 26, 26), 4)
    # words
    cv2.rectangle(pic, (0, 0), (MW - 3, 44), (26, 26, 26), -1)
    put(pic, 'UR5e on a shaking cart, in flashes, sparks and glare: after a knock it stops, waits, goes back   (simulation)', (16, 29), .66)
    put(pic, ('real speed' if sp[f] < 1.05 else f'{sp[f]:.0f}x speed') if sp[f] else '', (MW - 128, 29), .62, (120, 215, 255))
    if say and cl > .5:
        put(pic, say, (18, 130), .95, (80, 110, 255), 2)
    if cl > .5 and state in ('hold', 'back'):
        put(pic, 'IRON UP: WAITS UNTIL IT IS CALM' if state == 'hold' else f'BACK {q0[2]:.0f} mm, SOLDERS THE SPOT AGAIN', (18, 172), .95, (120, 215, 255), 2)
    # which sense counts
    tr, x_ = Z['trust'][i], 16
    cv2.rectangle(pic, (0, 44), (MW - 3, 84), (38, 38, 38), -1)
    for name, ok_, bad_ in (('camera', tr[0], 'dazzled, not used'), ('laser ring', tr[1], 'nothing'), ('motion sensor', tr[2], 'off')):
        cv2.circle(pic, (x_ + 8, 64), 8, (90, 220, 110) if ok_ else (70, 80, 255), -1, cv2.LINE_AA)
        w_ = name if ok_ else f'{name}: {bad_}'
        put(pic, w_, (x_ + 26, 70), .56, (235, 235, 235) if ok_ else (120, 140, 255))
        x_ += {'camera': 290, 'laser ring': 230, 'motion sensor': 220}[name]
    put(pic, '+ spring of the iron, joint angles', (x_ + 10, 70), .56, (170, 170, 170))
    if arc:
        put(pic, 'WELDING NEAR BY', (MW - 250, 70), .62, (255, 235, 200), 2)
    n = max(1, i - 25)
    vc = np.linalg.norm(Z['base'][i][:2] - Z['base'][n][:2]) / max(t[i] - t[n], 1e-6) * 1000
    vt = np.linalg.norm(Z['tip'][i][:2] - Z['tip'][max(0, i - 5)][:2]) / max(t[i] - t[max(0, i - 5)], 1e-6) * 1000
    y = MH - 78
    ov = pic[y:MH, :MW - 3].astype(np.float32) * .35
    pic[y:MH, :MW - 3] = ov.astype(np.uint8)
    put(pic, 'CART (own controller)', (16, y + 28), .56, (120, 215, 255))
    put(pic, f'programmed {PROG:.1f} mm/s, now {vc:.1f} mm/s', (16, y + 58), .60)
    put(pic, 'ARM (own controller, own senses, hears nothing from the cart)', (520, y + 28), .56, (90, 255, 120))
    put(pic, f"{SAY[state]}" + (f'   tip {vt:4.1f} mm/s   push {Z["force"][i]:.1f} N' if state == 'solder' else ''), (520, y + 58), .60)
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
    y0 = MH + 58
    pic[y0:y0 + mp.shape[0], 20:20 + mp.shape[1]] = mp
    put(pic, 'The panel from above.  Green: soldered, as measured in the simulator', (20, MH + 34), .56)
    bx = (base[0] - scene.X0) * PXM + 20
    cv2.rectangle(pic, (int(bx - .46 * PXM), y0 + mp.shape[0] + 6), (int(bx + .46 * PXM), y0 + mp.shape[0] + 22), (120, 215, 255), -1)
    put(pic, 'cart', (int(bx) - 16, y0 + mp.shape[0] + 19), .45, (20, 20, 20))
    # shake and error, the last ten seconds, same scale
    gx, gy, gw, gh, top = x0 + 44, MH + 62, SW - 60, 130, 10.0
    cv2.rectangle(pic, (x0, MH - 33 + 33), (1920, 1080), (26, 26, 26), -1)
    for mm in (0, 5, 10):
        yy = int(gy + gh * (1 - mm / top))
        cv2.line(pic, (gx, yy), (gx + gw, yy), (70, 70, 70), 1)
        put(pic, f'{mm}', (x0 + (22 if mm < 10 else 12), yy + 5), .42, (170, 170, 170))
    a0, b0 = np.searchsorted(t, now - 10), i + 1
    XY = lambda v: np.round(np.c_[gx + gw * (t[a0:b0] - now + 10) / 10, gy + gh * (1 - np.clip(v, 0, top) / top)] * 16).astype(np.int32)
    er = 1000 * Z['err']
    on = Z['work']
    if b0 - a0 > 2:
        cv2.polylines(pic, [XY(RIDE[a0:b0])], False, (120, 215, 255), 2, cv2.LINE_AA, 4)
        E_ = XY(er[a0:b0])
        for r0 in np.split(np.arange(b0 - a0), np.nonzero(np.diff(on[a0:b0].astype(int)))[0] + 1):
            if len(r0) > 1 and on[a0:b0][r0[0]]:
                cv2.polylines(pic, [E_[r0]], False, (90, 255, 120), 2, cv2.LINE_AA, 4)
    put(pic, 'Shake of the cart, mm', (x0 + 12, MH + 22), .5, (120, 215, 255))
    put(pic, 'Tip off the seam, mm', (x0 + 12, MH + 46), .5, (90, 255, 120))
    put(pic, f'{RIDE[max(0, i - 15):i + 1].max():.1f}', (x0 + 300, MH + 22), .5, (120, 215, 255))
    put(pic, f'{er[max(0, i - 15):i + 1].max():.1f}' if on[i] else '-', (x0 + 300, MH + 46), .5, (90, 255, 120))
    put(pic, 'last 10 s', (1920 - 92, 1080 - 8), .42, (170, 170, 170))
    if len(sys.argv) > 6:                                                                        # stills: film3.py ... <second of the run,...>
        cv2.imwrite(f'{out}/still_{f:05d}.png', pic)
        continue
    ff.stdin.write(pic.tobytes())
ff.stdin.close()
ff.wait()
print('part', part, 'of', parts, 'frames', len(frames), 'film', round(len(T) / FPS, 1), 's')
