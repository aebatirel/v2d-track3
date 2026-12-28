"""The world: a UR5e with a soldering iron and a camera on a four-wheeled cart, next to a 4 m panel of two metal sheets with four open seams.
World frame = panel frame: x along the panel (the way the cart drives), y across it (away from the cart), z up; the seams lie around y = 0.
UR5e: MuJoCo Menagerie (BSD-3-Clause), unmodified except gravity compensation (as the real controller does) and the tool on its flange."""
import os

import cv2
import mujoco
import numpy as np

UR5E = os.environ.get('UR5E_XML', '/home/user/google-deepmind/mujoco_menagerie/universal_robots_ur5e/ur5e.xml')
TOP = 0.70                                      # m, height of the panel
X0, X1, Y0, Y1 = -0.45, 3.75, -0.30, 0.34       # the panel in the world
PX = 0.0005                                     # m per texture pixel
WIDTH = 0.003                                   # m, open seam
R0 = 0.09                                       # m, wheel radius
TIP = 0.27                                      # m, flange to iron tip, spring at rest
CART = dict(x=-0.62, y=-0.66, wheel=0.09, wx=0.33, wy=0.27)
ARM_ON_CART = (0.10, 0.12, 0.60)                # arm base: ahead, towards the panel, height above the floor
JOINTS = ['shoulder_pan_joint', 'shoulder_lift_joint', 'elbow_joint', 'wrist_1_joint', 'wrist_2_joint', 'wrist_3_joint']


def seams(seed=None):
    """Four seams as polylines (n x 2, metres). seed None: the drawing. A number: the real panel, which differs from the drawing (place, height, shape)."""
    g = np.random.default_rng(seed)
    j = (lambda a: 0.0) if seed is None else (lambda a: float(g.uniform(-a, a)))
    out, x = [], j(0.02)
    a, p = 0.055 + j(0.012), 0.17 + j(0.015)                              # zigzag
    out.append(np.array([[0, 0], [p / 2, a], [1.5 * p, -a], [2.5 * p, a], [3.5 * p, -a], [4 * p, 0]]) + [x, j(0.03)])
    x += 4 * p + 0.13 + j(0.02)
    a, p, n = 0.060 + j(0.012), 0.27 + j(0.03), 2.5                       # wave
    u = np.linspace(0, n * p, 300)
    out.append(np.c_[u, a * np.sin(2 * np.pi * u / p)] + [x, j(0.03)])
    x += n * p + 0.13 + j(0.02)
    w, h = 0.095 + j(0.01), 0.060 + j(0.01)                               # steps
    S = [[0, -h]]
    for k, y in enumerate((0, h, 0, -h, 0, h)):
        S += [[(k + 1) * w, S[-1][1]], [(k + 1) * w, y]]
    out.append(np.array(S + [[7 * w, h]]) + [x, j(0.03)])
    x += 7 * w + 0.13 + j(0.02)
    r, s = 0.080 + j(0.01), 0.06                                          # two arches, one up, one down
    t = np.linspace(np.pi, 0, 80)
    A = np.c_[s + r + r * np.cos(t), r * np.sin(t)]
    B = np.c_[2 * s + 3 * r + r * np.cos(t), -r * np.sin(t)]
    out.append(np.vstack([[[0, 0]], A, B, [[3 * s + 4 * r, 0]]]) + [x, j(0.03)])
    if seed is not None:                                                   # each seam a little turned as well
        for k, P in enumerate(out):
            c, q = P[0].copy(), np.radians(g.uniform(-3, 3))
            out[k] = (P - c) @ np.array([[np.cos(q), np.sin(q)], [-np.sin(q), np.cos(q)]]) + c
    return out


def length(P):
    return float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())


def panel_picture(S, seed=0):
    """RGB texture, row 0 = far edge (y = Y1), column 0 = x = X0."""
    W, H = round((X1 - X0) / PX), round((Y1 - Y0) / PX)
    g = np.random.default_rng(1000 + seed)
    to = lambda P: np.c_[(P[:, 0] - X0) / PX, (Y1 - P[:, 1]) / PX]
    edge = np.vstack([[[X0 - 0.01, S[0][0, 1]]]] + S + [[[X1 + 0.01, S[-1][-1, 1]]]])     # the sheets meet along the seams and straight between them
    near = np.zeros((H, W), np.uint8)
    cv2.fillPoly(near, [np.round(np.vstack([to(edge), [[W + 20, H + 20], [-20, H + 20]]])).astype(np.int32)], 1)
    noise = np.zeros((H, W), np.float32)
    for cell, amp in ((4, .30), (12, .45), (40, .5), (160, .55)):                              # stains, scratches, patina: what a real sheet looks like close up
        n = g.standard_normal((H // cell + 3, W // cell + 3)).astype(np.float32)
        noise += amp * cv2.resize(n, (W, H), interpolation=cv2.INTER_CUBIC)
    streak = cv2.blur(g.standard_normal((H, W)).astype(np.float32), (61, 1)) * 2.5
    a = np.array([198, 122, 82], np.float32), np.array([158, 166, 174], np.float32)            # copper near the cart, zinc behind
    shade = 1 + 0.055 * noise + 0.05 * streak
    im = np.where(near[..., None] > 0, a[0], a[1]) * shade[..., None]
    im = np.clip(im, 0, 255).astype(np.uint8)
    for P in S:
        q = np.round(to(P) * 16).astype(np.int32)[None]
        cv2.polylines(im, q, False, (92, 78, 70), round(WIDTH / PX) + 3, cv2.LINE_AA, 4)
        cv2.polylines(im, q, False, (22, 18, 17), round(WIDTH / PX), cv2.LINE_AA, 4)
    return im


TYRE = dict(k=110000.0, c=600.0, load=375.0)        # per wheel, N/m, N s/m, N: solid rubber wheels, 3-4 mm of sag under load; the cart rocks at about 5 Hz and calms down within a second


def build(layout=1, bumps=True, shake=False):
    """shake: the rough cart (soft tyres, cables and higher strips on the floor, a lamp on a springy mast, a motion sensor in the foot of the arm). False: the cart of the first film, unchanged."""
    S = seams(layout)
    spec = mujoco.MjSpec()
    spec.option.timestep = 0.002
    spec.option.integrator = mujoco.mjtIntegrator.mjINT_IMPLICITFAST
    spec.option.cone = mujoco.mjtCone.mjCONE_ELLIPTIC
    spec.visual.global_.offwidth, spec.visual.global_.offheight = 1920, 1080
    spec.visual.map.znear, spec.visual.map.zfar = 0.01, 40
    spec.visual.quality.shadowsize = 4096
    spec.visual.headlight.ambient[:] = .32
    spec.visual.headlight.diffuse[:] = .38
    spec.visual.headlight.specular[:] = .05
    T = mujoco.mjtTextureRole.mjTEXROLE_RGB
    G = mujoco.mjtGeom

    def tex(name, im):
        t = spec.add_texture(name=name, type=mujoco.mjtTexture.mjTEXTURE_2D, height=im.shape[0], width=im.shape[1], nchannel=3)
        t.data = im.tobytes()

    def mat(name, rgba=(1, 1, 1, 1), texture=None, rep=None, spec_=.2, shin=.3, refl=0., emis=0.):
        m = spec.add_material(name=name, rgba=rgba, specular=spec_, shininess=shin, reflectance=refl, emission=emis)
        if texture:
            m.textures[T] = texture
        if rep:
            m.texrepeat = rep
    tex('panel', panel_picture(S, layout or 0))                            # MuJoCo: first row of the data = high y (checked: check_map.py)
    mat('panel', texture='panel', spec_=.12, shin=.2)
    g = np.random.default_rng(7)
    fl = np.clip(118 + 5 * cv2.resize(g.standard_normal((64, 64)).astype(np.float32), (512, 512)) + 2.5 * g.standard_normal((512, 512)), 0, 255)
    fl[:3], fl[:, :3] = 92, 92
    tex('floor', np.repeat(fl[..., None], 3, 2).astype(np.uint8))
    mat('floor', texture='floor', rep=(12, 12), spec_=.1, refl=.06)
    for n, c in dict(white=(.93, .94, .95, 1), dark=(.10, .11, .13, 1), blue=(.16, .36, .62, 1), frame=(.30, .33, .37, 1), tyre=(.06, .06, .06, 1), yellow=(.95, .75, .10, 1),
                     steel=(.72, .73, .75, 1), wall=(.70, .73, .76, 1)).items():
        mat(n, c, spec_=.4 if n in ('steel', 'white') else .15)
    mat('hot', (1.0, .45, .12, 1), emis=.9)
    mat('lamp', (.2, 1., .4, 1), emis=1.)
    sky = spec.add_texture(name='sky', type=mujoco.mjtTexture.mjTEXTURE_SKYBOX, builtin=mujoco.mjtBuiltin.mjBUILTIN_GRADIENT, width=256, height=1536)
    sky.rgb1, sky.rgb2 = [.80, .84, .88], [.45, .50, .56]
    w = spec.worldbody
    w.add_light(pos=[1.0, -2.5, 4.2], dir=[.12, .5, -1], type=mujoco.mjtLightType.mjLIGHT_DIRECTIONAL, castshadow=True, diffuse=[.52, .51, .49], specular=[.2, .2, .2])
    w.add_light(pos=[3.0, 2.5, 3.5], dir=[-.4, -.6, -1], type=mujoco.mjtLightType.mjLIGHT_DIRECTIONAL, castshadow=False, diffuse=[.20, .21, .24], specular=[.05, .05, .05])
    solid = dict(contype=1, conaffinity=1)
    ghost = dict(contype=0, conaffinity=0)
    w.add_geom(name='floor', type=G.mjGEOM_PLANE, size=[12, 12, .1], material='floor', friction=[.9, .005, .0001], **solid)
    w.add_geom(type=G.mjGEOM_BOX, size=[6, .05, 1.6], pos=[1.6, 2.6, 1.6], material='wall', **ghost)
    w.add_geom(type=G.mjGEOM_BOX, size=[6, .052, .12], pos=[1.6, 2.6, .12], material='frame', **ghost)
    w.add_geom(type=G.mjGEOM_BOX, size=[6, .05, 1.6], pos=[1.6, -3.4, 1.6], material='wall', **ghost)
    w.add_geom(type=G.mjGEOM_BOX, size=[6, .052, .12], pos=[1.6, -3.4, .12], material='frame', **ghost)
    for x in np.arange(-3.4, 7, 1.7):                                      # uprights on the walls, so that the drive can be seen
        w.add_geom(type=G.mjGEOM_BOX, size=[.05, .07, 1.6], pos=[x, -3.36, 1.6], material='frame', **ghost)
    for y in (-1.08, -0.345):
        w.add_geom(type=G.mjGEOM_BOX, size=[2.9, .02, .0004], pos=[1.45, y, .0004], material='yellow', **ghost)
    cx, cy, hx, hy = (X0 + X1) / 2, (Y0 + Y1) / 2, (X1 - X0) / 2, (Y1 - Y0) / 2
    w.add_geom(name='panel', type=G.mjGEOM_BOX, size=[hx, hy, .004], pos=[cx, cy, TOP - .004], material='panel', friction=[.15, .005, .0001], **solid)
    w.add_geom(type=G.mjGEOM_BOX, size=[hx - .01, hy - .01, .02], pos=[cx, cy, TOP - .0285], material='frame', **ghost)
    for x in np.linspace(X0 + .12, X1 - .12, 4):
        for y in (Y0 + .07, Y1 - .07):
            w.add_geom(type=G.mjGEOM_BOX, size=[.025, .025, (TOP - .048) / 2], pos=[x, y, (TOP - .048) / 2], material='frame', **ghost)
        w.add_geom(type=G.mjGEOM_BOX, size=[.02, hy - .09, .02], pos=[x, cy, .16], material='frame', **ghost)
    if bumps:                                                              # an uneven floor: three flat strips (cable covers) across the lane
        for x, h in ((.35, .0012), (1.35, .0010), (2.35, .0014)) if not shake else ((.42, .0030), (1.55, .0025), (2.62, .0035)):
            w.add_geom(type=G.mjGEOM_BOX, size=[.05, .40, h / 2], pos=[x, CART['y'], h / 2], material='dark', friction=[.9, .005, .0001], **solid)
        for x, a, r in ((-.35, .35, .0025), (.98, -.30, .0030), (2.08, .45, .0030)) if shake else ():        # cables lying askew: one wheel after the other goes over them
            e = np.array([np.sin(a), np.cos(a)]) * .42
            w.add_geom(type=G.mjGEOM_CAPSULE, fromto=[x - e[0], CART['y'] - e[1], r * .9, x + e[0], CART['y'] + e[1], r * .9], size=[r, 0, 0], material='tyre', friction=[.9, .005, .0001], **solid)
    # ---- the cart
    c = w.add_body(name='cart', pos=[CART['x'], CART['y'], 0])
    c.add_freejoint(name='cart')
    c.add_geom(type=G.mjGEOM_BOX, size=[.46, .25, .13], pos=[0, 0, .25], material='white', mass=95, **ghost)
    c.add_geom(type=G.mjGEOM_BOX, size=[.47, .30, .012], pos=[0, 0, .392], material='dark', mass=8, **ghost)
    c.add_geom(type=G.mjGEOM_BOX, size=[.462, .252, .02], pos=[0, 0, .20], material='blue', mass=.1, **ghost)
    c.add_geom(type=G.mjGEOM_BOX, size=[.11, .11, .098], pos=[ARM_ON_CART[0], ARM_ON_CART[1], .502], material='frame', mass=6, **ghost)
    c.add_geom(type=G.mjGEOM_BOX, size=[.13, .16, .09], pos=[-.27, -.08, .494], material='frame', mass=8, **ghost)      # the arm's own controller box
    c.add_geom(type=G.mjGEOM_BOX, size=[.10, .002, .05], pos=[-.27, -.242, .50], material='blue', mass=.01, **ghost)
    mast, up = c, np.zeros(3)
    if shake:
        mast, up = c.add_body(name='mast', pos=[-.38, .20, .404]), np.array([-.38, .20, .404])
        for n, ax in (('mastx', [1, 0, 0]), ('masty', [0, 1, 0])):
            mast.add_joint(name=n, type=mujoco.mjtJoint.mjJNT_HINGE, axis=ax, stiffness=9.5, damping=.035, armature=.0005)
    mast.add_geom(type=G.mjGEOM_CYLINDER, size=[.012 if not shake else .006, .16, 0], pos=np.array([-.38, .20, .56]) - up, material='steel', mass=.2 if not shake else .08, **ghost)
    mast.add_geom(name='lamp', type=G.mjGEOM_CYLINDER, size=[.028, .04, 0], pos=np.array([-.38, .20, .76]) - up, material='lamp', mass=.1 if not shake else .25, **ghost)
    c.add_site(name='gyro', pos=[0, 0, .25])
    for i, (sx, sy) in enumerate(((1, 1), (1, -1), (-1, 1), (-1, -1))):
        b = c.add_body(name=f'wheel{i}', pos=[sx * CART['wx'], sy * CART['wy'], CART['wheel']])
        if shake:                                                           # the tyre gives: a stiff spring with little damping, set so that the cart stands level under its load
            b.add_joint(name=f'tyre{i}', type=mujoco.mjtJoint.mjJNT_SLIDE, axis=[0, 0, 1], stiffness=TYRE['k'], damping=TYRE['c'], springref=-TYRE['load'] / TYRE['k'])
        b.add_joint(name=f'wheel{i}', type=mujoco.mjtJoint.mjJNT_HINGE, axis=[0, 1, 0], armature=.02, damping=.05)
        r = CART['wheel'] * (1.004 if sy > 0 else 0.998)                    # worn wheels: the cart's controller does not know this
        b.add_geom(type=G.mjGEOM_CYLINDER, size=[r, .025, 0], quat=[.70711, .70711, 0, 0], material='tyre', mass=1.6, friction=[.9, .005, .0001], condim=3, **solid)
        b.add_geom(type=G.mjGEOM_CYLINDER, size=[.05, .027, 0], quat=[.70711, .70711, 0, 0], material='steel', mass=.2, **ghost)
        b.add_geom(type=G.mjGEOM_BOX, size=[.045, .0285, .007], material='dark', mass=.01, **ghost)
        a = spec.add_actuator(name=f'wheel{i}', target=f'wheel{i}', trntype=mujoco.mjtTrn.mjTRN_JOINT)
        a.set_to_velocity(kv=60)
        a.forcerange, a.forcelimited = [-40, 40], True
    spec.add_sensor(name='gyro', type=mujoco.mjtSensor.mjSENS_GYRO, objtype=mujoco.mjtObj.mjOBJ_SITE, objname='gyro')
    # ---- the arm
    ur = mujoco.MjSpec.from_file(UR5E)
    for k in list(ur.keys):
        ur.delete(k)
    for b in ur.bodies:
        b.gravcomp = 1
        for q in b.geoms:
            if q.classname.name != 'visual':
                q.contype = q.conaffinity = 0
                q.group = 4
    c.add_frame(name='armbase', pos=ARM_ON_CART).attach_body(ur.body('base'), '', '')
    if shake:                                                               # the arm's own motion sensor (accelerometer and gyro) in its foot
        c.add_site(name='foot', pos=ARM_ON_CART, group=5)
        for n, k in (('foot_acc', mujoco.mjtSensor.mjSENS_ACCELEROMETER), ('foot_gyro', mujoco.mjtSensor.mjSENS_GYRO), ('foot_vel', mujoco.mjtSensor.mjSENS_FRAMELINVEL)):
            spec.add_sensor(name=n, type=k, objtype=mujoco.mjtObj.mjOBJ_SITE, objname='foot')
    f = spec.body('wrist_3_link')
    s0 = spec.site('attachment_site')
    t = f.add_body(name='tool', pos=s0.pos, quat=s0.quat)                   # z of this body: out of the flange, down to the panel when at work
    t.gravcomp = 1
    t.add_geom(type=G.mjGEOM_CYLINDER, size=[.034, .008, 0], pos=[0, 0, .008], material='dark', mass=.15, **ghost)
    t.add_geom(type=G.mjGEOM_BOX, size=[.055, .016, .005], pos=[.045, 0, .02], material='steel', mass=.1, **ghost)
    t.add_geom(type=G.mjGEOM_BOX, size=[.013, .045, .011], pos=[.095, 0, .034], material='white', mass=.12, **ghost)       # the camera
    t.add_geom(type=G.mjGEOM_CYLINDER, size=[.006, .004, 0], pos=[.095, 0, .047], material='dark', mass=.01, **ghost)
    t.add_camera(name='wrist', pos=[.095, 0, .052], xyaxes=[1, 0, 0, 0, -1, 0], fovy=62)     # looks along +z of the tool
    p = t.add_body(name='iron', pos=[0, 0, 0])
    p.gravcomp = 1
    p.add_joint(name='spring', type=mujoco.mjtJoint.mjJNT_SLIDE, axis=[0, 0, -1], range=[0, .014], limited=True, stiffness=500, damping=12, armature=.01)
    d = np.array([-np.sin(np.radians(24)), 0, -np.cos(np.radians(24))])                       # iron: from the tip up and back
    at = lambda u: list(np.array([0, 0, TIP]) + u * d)
    p.add_geom(name='tip', type=G.mjGEOM_SPHERE, size=[.0016, 0, 0], pos=[0, 0, TIP - .0016], material='hot', mass=.005, friction=[.15, .005, .0001], solref=[.006, 1], **solid)
    for u0, u1, r, m in ((.001, .022, .0022, 'hot'), (.020, .075, .0042, 'steel'), (.072, .085, .011, 'steel'), (.085, .20, .0125, 'blue'), (.20, .235, .010, 'dark')):
        p.add_geom(type=G.mjGEOM_CAPSULE if m == 'hot' else G.mjGEOM_CYLINDER, fromto=at(u0) + at(u1), size=[r, 0, 0], material=m, mass=.03, **ghost)
    p.add_site(name='tip', pos=[0, 0, TIP])
    t.add_geom(type=G.mjGEOM_BOX, size=[.010, .017, .035], pos=[-.075, 0, .075], material='steel', mass=.05, **ghost)
    t.add_geom(type=G.mjGEOM_BOX, size=[.045, .012, .005], pos=[-.04, 0, .036], material='steel', mass=.05, **ghost)
    return spec, S


if __name__ == '__main__':
    import time
    spec, S = build(1)
    m = spec.compile()
    d = mujoco.MjData(m)
    q = np.array([1.2, -1.6, 2.0, -1.97, -1.5708, 0])
    for n, v in zip(JOINTS, q):
        d.qpos[m.joint(n).qposadr[0]] = v
    mujoco.mj_forward(m, d)
    print('bodies', m.nbody, 'mass', m.body_mass.sum(), 'seams', [round(length(P), 2) for P in S], 'total', round(sum(map(length, S)), 2), 'ends', S[-1][-1])
    print('flange', d.body('tool').xpos, '\n', d.body('tool').xmat.reshape(3, 3).round(2), 'base', d.body('base').xpos)
    r = mujoco.Renderer(m, 1080, 1920)
    cam = mujoco.MjvCamera()
    cam.lookat[:], cam.distance, cam.azimuth, cam.elevation = [.1, -.2, .6], 3.0, 40, -28
    t = time.time(); r.update_scene(d, cam); im = r.render(); print('1080p s', time.time() - t)
    cv2.imwrite('/tmp/claude-0/s/075597499440/scratchpad/sc.jpg', cv2.resize(im[..., ::-1], (1280, 720)))
