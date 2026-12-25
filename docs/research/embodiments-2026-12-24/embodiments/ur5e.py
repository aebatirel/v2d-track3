"""UR5e + Robotiq 2F-85 behind the robot contract (CONTRACT.md), in MuJoCo.

Models: MuJoCo Menagerie (universal_robots_ur5e, robotiq_2f85), loaded through robot_descriptions, unmodified except:
gravity compensation on the arm and gripper bodies and velocity feedforward in the servo command (a UR controller does
both), and a wrist force sensor (the e-Series has one).

**TCP.** The library puts the TCP on the face of the pad that does not move when the jaws close (the SO-101's fixed
jaw). Here both fingers move, so the TCP is the face of finger A (on the -x side of the closing axis), at the pads'
middle height. `h` is its distance from the middle between the fingers: half the gap of the joint vector asked about,
or, while a part is held ("latched"), half the gap measured at the grasp, so the middle of the part is always at
TCP + h x. Opening the jaws does not move the hand; finger A then has `play`: a TCP move along -x (stepping the
"fixed" pad off a part) is first taken from it, and only what is left moves the hand.

**Joint vector** (7 numbers): pan, lift, elbow, wrist 1, wrist 3 (tool roll, 0 = closing axis along the work frame's
x), jaw (driver angle, rad), wrist 2. Slots 4 and 5 are the ones the library reads (roll, jaw).
"""
import json
import os

import mujoco
import numpy as np

from actions.robot import GRASP_MARGIN, JAM_T, TRACK_MAX, Grasp, Robot
from sim.control import min_jerk, rot_err, topdown_R
from sim.pick_place import CAM_NOMINAL

HERE = os.path.dirname(os.path.abspath(__file__))
BASE_XY = tuple(float(v) for v in os.environ.get('UR_BASE', '-0.22,0.133').split(','))             # the arm's base in the work frame
PAD_HALF_H, PAD_HALF_W = 0.01875, 0.011   # 2F-85 pad boxes
GAP_MAX, GAP_MIN = 0.085, 0.001
RISE_Z = 0.26                      # m: TCP height at which a hand on its side may turn and swing home
SQUEEZE = 0.008                    # m: the fingers aim this far inside the width the camera saw (SO-101: 4 mm). The
#                                    camera reads up to 3 mm too wide and this gripper's opening is exact, so with 4 mm
#                                    good grips counted as misses (unseen task `bridge`, 3 of 20)
PADS = os.environ.get('UR_PADS', 'menagerie')     # pad friction: 'kit' (1.0, as the SO-101 model) or 'menagerie' (0.6-0.7)
KD_KP = 0.2                        # Menagerie's servo: kd / kp (s), both joint sizes
CTRL_PER_RAD = 255 / 0.8
API = [0, 1, 2, 3, 5]              # arm joints in slots 0-4 of the joint vector; slot 6 is arm joint 4 (wrist 2)
F_GUARD = 6.0                      # N: descend_compliant stops pressing above this
F_DEAD, ADMIT = 0.8, 1.0e-4        # N, m per N per tick: sideways admittance
ADMIT_MAX = 0.004                  # m (as the SO-101 layer)
SPIRAL_PITCH, SPIRAL_V = 0.001, 0.015   # m per turn, m/s: search when a compliant descent is held up


def _paths():
    from robot_descriptions import robotiq_2f85_mj_description as g
    from robot_descriptions import ur5e_mj_description as a
    return a.MJCF_PATH, g.MJCF_PATH


def gripper_table():
    """Driver angle -> gap and pads' middle depth below the flange (m), measured once on the gripper alone."""
    path = os.path.join(HERE, 'gripper_2f85_table.json')
    if not os.path.exists(path):
        m = mujoco.MjModel.from_xml_path(_paths()[1])
        d = mujoco.MjData(m)
        rows = []
        for c in np.linspace(0, 255, 52):
            d.ctrl[0] = c
            for _ in range(1000):
                mujoco.mj_step(m, d)
            P = [(d.geom(f'{s}_pad1').xpos + d.geom(f'{s}_pad2').xpos) / 2 for s in ('right', 'left')]
            rows.append([float(d.joint('right_driver_joint').qpos[0]), float(
                         np.linalg.norm(P[0] - P[1]) - 0.008), float((P[0][2] + P[1][2]) / 2)])
        json.dump(dict(columns=['driver_rad', 'gap_m', 'pad_depth_m'], rows=rows), open(path, 'w'), indent=0)
    return np.array(json.load(open(path))['rows'])


def _arm_spec():
    spec = mujoco.MjSpec.from_file(_paths()[0])
    for k in list(spec.keys):
        spec.delete(k)
    for l in list(spec.lights):
        spec.delete(l)
    spec.body('base').pos = [*BASE_XY, 0.0]
    return spec


def base_spec(mjcf_path=None, center=(0.12, 0.05, 0.1)):
    """The kit's sim.scene.base_spec with this robot: arm, gripper, table, lights, same solver options."""
    spec = _arm_spec()
    grip = mujoco.MjSpec.from_file(_paths()[1])
    spec.attach(grip, site=spec.site('attachment_site'), prefix='g_')
    for b in spec.bodies[1:]:
        b.gravcomp = 1.0
    if PADS == 'kit':                                  # the same rubber as the kit gives the SO-101's pads
        for side in ('left', 'right'):
            for i in (1, 2):
                g = spec.geom(f'g_{side}_pad{i}')
                g.friction, g.condim = [1.0, 0.01, 0.0001], 4
    spec.option.timestep = 0.002
    spec.option.cone = mujoco.mjtCone.mjCONE_ELLIPTIC
    spec.option.impratio = 10
    spec.option.integrator = mujoco.mjtIntegrator.mjINT_IMPLICITFAST
    spec.visual.global_.offwidth, spec.visual.global_.offheight = 1280, 960
    spec.stat.extent = 0.6
    spec.stat.center = list(center)
    spec.add_sensor(name='wrist_force', type=mujoco.mjtSensor.mjSENS_FORCE, objtype=mujoco.mjtObj.mjOBJ_SITE,
                    objname='attachment_site')
    wb = spec.worldbody
    spec.add_texture(name='grid', type=mujoco.mjtTexture.mjTEXTURE_2D, builtin=mujoco.mjtBuiltin.mjBUILTIN_CHECKER,
                     rgb1=[0.55, 0.47, 0.38], rgb2=[0.52, 0.44, 0.35], width=300, height=300)
    mat = spec.add_material(name='table')
    mat.textures[mujoco.mjtTextureRole.mjTEXROLE_RGB] = 'grid'
    mat.texrepeat = [8, 8]
    wb.add_geom(name='table', type=mujoco.mjtGeom.mjGEOM_PLANE, size=[0.6, 0.6, 0.01], pos=[0.15, 0, 0],
                material='table', friction=[0.8, 0.005, 0.0001])
    wb.add_light(name='sun', pos=[0.3, -0.2, 1.2], dir=[-0.2, 0.15, -1], diffuse=[0.7, 0.7, 0.7],
                 type=mujoco.mjtLightType.mjLIGHT_DIRECTIONAL, castshadow=True)
    wb.add_light(name='fill', pos=[-0.3, 0.4, 0.8], dir=[0.3, -0.4, -0.8], diffuse=[0.3, 0.3, 0.3])
    return spec


class Arm:
    """The simulated arm: kinematics of the flange (on an arm-only model), and tick(): one 10 ms servo command.
    Every motion is a sequence of ticks; none has to start or end at rest."""

    def __init__(self, model, data, ctrl_dt=0.01):
        self.m, self.d, self.ctrl_dt = model, data, ctrl_dt
        self.n_sub = int(round(ctrl_dt / model.opt.timestep))
        self.mk = _arm_spec().compile()
        self.dk = mujoco.MjData(self.mk)
        self.sid = self.mk.site('attachment_site').id
        self.lo, self.hi = self.mk.jnt_range[:, 0], self.mk.jnt_range[:, 1]
        self.table = gripper_table()
        self.act = model.actuator('g_fingers_actuator').id
        self.jq = [model.jnt_qposadr[model.joint(f'g_{s}_driver_joint').id] for s in ('right', 'left')]
        self.fs = model.sensor('wrist_force').adr[0]
        self.a_des = data.qpos[:6].copy()
        self.jaw_des = float(np.mean(data.qpos[self.jq]))
        self.t, self.hooks = 0.0, []

    def flange(self, a):
        self.dk.qpos[:] = a
        mujoco.mj_kinematics(self.mk, self.dk)
        return self.dk.site_xpos[self.sid].copy(), self.dk.site_xmat[self.sid].reshape(3, 3).copy()

    def ik(self, p, R, a0, iters, w_rot, lam=1e-4):
        a = np.array(a0, float)
        jp, jr = np.zeros((3, 6)), np.zeros((3, 6))
        for _ in range(iters):
            self.dk.qpos[:] = a
            mujoco.mj_kinematics(self.mk, self.dk)
            mujoco.mj_comPos(self.mk, self.dk)
            e = np.r_[p - self.dk.site_xpos[self.sid], w_rot * rot_err(R, self.dk.site_xmat[self.sid].reshape(3, 3))]
            if np.linalg.norm(e[:3]) < 1e-4 and np.linalg.norm(e[3:]) < 1e-3 * w_rot:
                break
            mujoco.mj_jacSite(self.mk, self.dk, jp, jr, self.sid)
            J = np.r_[jp, w_rot * jr]
            da = J.T @ np.linalg.solve(J @ J.T + lam * np.eye(6), e)
            n = np.linalg.norm(da)
            if n > 0.4:
                da *= 0.4 / n
            a = np.clip(a + da, self.lo, self.hi)
        return a

    def gap_of(self, jaw):
        return float(np.interp(jaw, self.table[:, 0], self.table[:, 1]))

    def jaw_of(self, gap):
        return float(np.interp(gap, self.table[::-1, 1], self.table[::-1, 0]))

    def depth(self, gap):
        return float(np.interp(gap, self.table[::-1, 1], self.table[::-1, 2]))

    def jaw_now(self):
        return float(np.mean(self.d.qpos[self.jq]))

    def force(self):
        """Force the world applies to the hand (world frame, N), from the wrist sensor (offset not removed)."""
        R = self.d.site_xmat[self.m.site('attachment_site').id].reshape(3, 3)
        return -R @ self.d.sensordata[self.fs:self.fs + 3]

    def tick(self, a, jaw):
        vel = (a - self.a_des) / self.ctrl_dt
        self.d.ctrl[:6] = a + KD_KP * vel
        self.d.ctrl[self.act] = jaw * CTRL_PER_RAD
        self.a_des, self.jaw_des = np.array(a, float), float(jaw)
        for _ in range(self.n_sub):
            mujoco.mj_step(self.m, self.d)
        self.t += self.ctrl_dt
        for h in self.hooks:
            h(self)

    def hold(self, T, jaw=None):                      # used by the scoring code (STAND_S)
        for _ in range(int(round(T / self.ctrl_dt))):
            self.tick(self.a_des, self.jaw_des if jaw is None else jaw)


# flange frame -> contract frame: x (closing) = flange x, z (away from the tips) = -flange z
F2C = np.array([[1.0, 0, 0], [0, -1.0, 0], [0, 0, -1.0]])


def _rotvec(v):
    q, R = np.zeros(4), np.zeros(9)
    n = np.linalg.norm(v)
    mujoco.mju_axisAngle2Quat(q, v / max(n, 1e-12), n)
    mujoco.mju_quat2Mat(R, q)
    return R.reshape(3, 3)


class UR5eRobot(Robot):
    """The contract's calls. Inherits look, show, log, report, checkpoint, follow_points, lift, release, insert."""

    def __init__(self, arm, cam, data, rng, **kw):
        super().__init__(arm, cam, data, rng, **kw)
        self._h = None                 # latched half gap while a part is held (and until the hand goes home)
        self._play = 0.0
        self._hp = None
        self._inserting = False

    # ---------------------------------------------------------------- joint vector, TCP
    def _pack(self, a, jaw):
        q = np.empty(7)
        q[:5] = a[API]
        q[4] -= ROLL0
        q[5], q[6] = jaw, a[4]
        return q

    def _arm_of(self, q):
        q = np.asarray(q, float)
        a = self._arm.a_des.copy()
        a[API] = q[:5]
        a[5] += ROLL0
        if len(q) > 6:
            a[4] = q[6]
        return a

    def _tool(self, jaw):
        """(h, depth) of the TCP for a jaw value, or the latched ones."""
        gap = 2 * self._h if self._h is not None else self._arm.gap_of(jaw)
        return gap / 2, self._arm.depth(gap)

    def _fk(self, a, tool):
        pf, Rf = self._arm.flange(a)
        R = Rf @ F2C
        return pf - R[:, 2] * tool[1] - R[:, 0] * tool[0], R

    def _ik(self, p, R, a0, tool, iters=80, w_rot=0.25):
        R = np.asarray(R, float)
        pf = np.asarray(p, float) + R[:, 0] * tool[0] + R[:, 2] * tool[1]
        a = self._arm.ik(pf, R @ F2C.T, a0, iters, w_rot)
        x, Rx = self._fk(a, tool)
        return a, float(np.linalg.norm(p - x)), float(np.linalg.norm(rot_err(R, Rx)))

    @property
    def q(self):
        return self._pack(self._arm.a_des, self._arm.jaw_des)

    def tcp(self):
        return self._fk(self._arm.a_des, self._tool(self._arm.jaw_des))[0]

    def tcp_measured(self):
        return self._fk(self._d.qpos[:6].copy(), self._tool(self._arm.jaw_des))[0]

    def gap(self):
        return self._arm.gap_of(self._arm.jaw_now())

    def jaw(self, gap):
        return self._arm.jaw_of(gap)

    def fk(self, q):
        return self._fk(self._arm_of(q), self._tool(q[5]))

    def ik(self, p, R, q0, iters=80, w_rot=0.25):
        a, ep, er = self._ik(p, R, self._arm_of(q0), self._tool(q0[5]), iters, w_rot)
        return self._pack(a, q0[5]), ep, er

    def seed(self, p):
        a = A_SEED.copy()
        a[0] += np.arctan2(p[1] - BASE_XY[1], p[0] - BASE_XY[0])
        return self._pack(a, self._arm.jaw_of(0.05))

    def hand_points(self, q):
        if self._hp is None:
            m = self._arm.m
            root = m.body('wrist_2_link').id
            ids = set()
            for b in range(m.nbody):                             # wrist 2 and everything beyond it
                k = b
                while k > 0 and k != root:
                    k = m.body_parentid[k]
                if k == root:
                    ids.add(b)
            self._hp = [], mujoco.MjData(m)
            for g in range(m.ngeom):
                if m.geom_bodyid[g] not in ids or not (m.geom_contype[g] or m.geom_conaffinity[g]):
                    continue
                if m.geom_type[g] == mujoco.mjtGeom.mjGEOM_MESH:
                    k = m.geom_dataid[g]
                    V = m.mesh_vert[m.mesh_vertadr[k]:m.mesh_vertadr[k] + m.mesh_vertnum[k]]
                    loc = V[np.linspace(0, len(V) - 1, min(60, len(V))).astype(int)]
                else:
                    s = m.geom_size[g].copy()
                    if m.geom_type[g] in (mujoco.mjtGeom.mjGEOM_CYLINDER, mujoco.mjtGeom.mjGEOM_CAPSULE):
                        s = np.array([s[0], s[0], s[1]])
                    loc = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) * s
                self._hp[0].append((g, loc))
        geoms, d = self._hp
        self._pose_model(d, q)
        return np.vstack([d.geom_xpos[g] + loc @ d.geom_xmat[g].reshape(3, 3).T for g, loc in geoms])

    def _pose_model(self, d, q):
        """Scratch state with the arm at q and the fingers near the jaw value (the four-bar's joints: driver and
        spring link turn by the jaw angle, the follower back by it)."""
        m = self._arm.m
        d.qpos[:6] = self._arm_of(q)
        for s in ('right', 'left'):
            for j, k in (('driver', 1), ('spring_link', 1), ('follower', -1)):
                d.qpos[m.jnt_qposadr[m.joint(f'g_{s}_{j}_joint').id]] = k * q[5]
        mujoco.mj_kinematics(m, d)

    def camera_sees(self, q, pts):
        m = self._arm.m
        if self._dvis is None:
            self._dvis = mujoco.MjData(m)
        d = self._dvis
        self._pose_model(d, q)
        cam, gid, seen = np.asarray(CAM_NOMINAL['pos'], float), np.array([-1], dtype=np.int32), 0
        for p in pts:
            v = p - cam
            dist = np.linalg.norm(v)
            hit = mujoco.mj_ray(m, d, cam, v / dist, np.array([0, 0, 1, 0, 0, 0], np.uint8), 0, -1, gid)
            seen += not (0 <= hit < dist - 0.002)
        return seen / len(pts)

    # ---------------------------------------------------------------- motion
    def play_joints(self, t, Q, jaw=None):
        """Timed joint path: Q (k x 7) at times t (s, from now, t[0] >= 0); no stop at the ends. jaw: values at t."""
        t = np.asarray(t, float)
        A = np.array([self._arm_of(q) for q in Q])
        n = int(round(t[-1] / self._arm.ctrl_dt))
        self._budget(n * self._arm.ctrl_dt)
        for i in range(1, n + 1):
            s = i * self._arm.ctrl_dt
            self._arm.tick(np.array([np.interp(s, t, A[:, k]) for k in range(6)]),
                           self._arm.jaw_des if jaw is None else float(np.interp(s, t, jaw)))

    def play_tool(self, p_fn, R_fn, T, jaw_fn=None, w_rot=0.25, tool_fn=None):
        """Timed tool path: p_fn(s), R_fn(s) at s seconds from now; may start and end moving. Returns the worst IK
        error (m). follow and move_line are this with a rest-to-rest timing."""
        self._budget(T)
        n = max(1, int(round(T / self._arm.ctrl_dt)))
        a, worst, tool = self._arm.a_des.copy(), 0.0, self._tool(self._arm.jaw_des)
        for i in range(1, n + 1):
            s = T * i / n
            jaw = self._arm.jaw_des if jaw_fn is None else jaw_fn(s)
            a, ep, _ = self._ik(p_fn(s), R_fn(s), a, tool if tool_fn is None else tool_fn(s), w_rot=w_rot)
            worst = max(worst, ep)
            self._arm.tick(a, jaw)
        return worst

    def hold(self, T, jaw=None):
        self._budget(T)
        self._arm.hold(T, jaw)

    def move_joints(self, q, T, jaw=None):
        self._budget(T)
        a0, a1, j0 = self._arm.a_des.copy(), self._arm_of(q), self._arm.jaw_des
        j1 = j0 if jaw is None else jaw
        n = max(1, int(round(T / self._arm.ctrl_dt)))
        for i in range(1, n + 1):
            s = min_jerk(i / n)
            self._arm.tick(a0 + s * (a1 - a0), j0 + s * (j1 - j0))

    def follow(self, p_fn, R_fn, T, jaw_fn=None, max_pos_err=0.004, w_rot=0.25):
        worst = self.play_tool(lambda s: p_fn(s / T), lambda s: R_fn(s / T), T,
                               None if jaw_fn is None else lambda s: jaw_fn(s / T), w_rot)
        return worst <= max_pos_err, worst

    def move_line(self, p, R, T, jaw_fn=None, w_rot=0.25):
        p, R = np.asarray(p, float), np.asarray(R, float)
        p0 = self.tcp()
        if self._play > 0:                              # finger A steps off within the room it has opened
            back = min(max(0.0, -(p - p0) @ R[:, 0]), self._play)
            if back > 0:
                self._h += back                         # finger A is this much further out than latched
                self._play -= back
                p0 = self.tcp()
        # a new orientation is turned to along the line (the kit's robot asks for all of it in the first tick)
        R0 = self._now_R()
        v = rot_err(R, R0)
        R_fn = (lambda u: R) if np.linalg.norm(v) < 1e-3 else (lambda u: _rotvec(min_jerk(u) * v) @ R0)
        return self.follow(lambda u: p0 + min_jerk(u) * (p - p0), R_fn, T, jaw_fn, w_rot=w_rot)

    def _now_R(self):
        return self._fk(self._arm.a_des, (0.0, 0.0))[1]

    def _rise(self):
        """Before folding away with the hand on its side: straight up, as it is, until it is above the parts. The swing
        home turns the hand, and from here the fingers would sweep through what was just set down (unseen task `bottle`)."""
        R, p = self._now_R(), self.tcp()
        if R[2, 2] > 0.8 or p[2] > RISE_Z:
            return
        to = np.r_[p[:2], RISE_Z]
        for z in np.linspace(p[2], RISE_Z, 6)[1:]:
            if self._ik(np.r_[p[:2], z], R, self._arm.a_des, self._tool(self._arm.jaw_des), 150)[1] > 0.004:
                return                                    # out of reach that way: fold away directly
        self.move_line(to, R, max(0.6, (RISE_Z - p[2]) / 0.25))

    def home(self, T=1.5, settle=0.4):
        self._rise()
        self.move_joints(self._pack(A_HOME, 0.0), T, jaw=self._arm.jaw_of(0.05))
        self._h, self._play = None, 0.0
        self.hold(settle)

    def open(self, gap, T=0.3):
        gap = min(gap, GAP_MAX)
        self._budget(T)
        j0, j1 = self._arm.jaw_des, self._arm.jaw_of(gap)
        if self._h is not None:
            self._play = max(0.0, gap / 2 - self._h)
        n = max(1, int(round(T / self._arm.ctrl_dt)))
        for i in range(1, n + 1):
            self._arm.tick(self._arm.a_des, j0 + min_jerk(i / n) * (j1 - j0))

    # ---------------------------------------------------------------- grasp
    def grasp(self, q_pre, at, closed_at, R, width, gap_open, close_s=0.5, lift=0.015, lift_s=0.5,
              check_before_lift=False, track_max=TRACK_MAX):
        """Same promise as the SO-101's: both pads converge on where the part was seen. The hand goes over the
        part's middle (closed_at + width / 2 along x), open to gap_open, down, and both fingers close; the arm keeps
        the pads at one height (they travel on an arc). Then lift and check, from the encoders."""
        x = R[:, 0]
        mid = np.asarray(closed_at, float) + x * width / 2
        gap_open = min(gap_open, GAP_MAX)
        z_pre = self.fk(q_pre)[0][2]
        self._h, self._play = None, 0.0
        tool = lambda gap: (0.0, self._arm.depth(gap))
        a, _, _ = self._ik(np.r_[mid[:2], z_pre], R, self._arm_of(q_pre), tool(gap_open), 150)
        self.move_joints(self._pack(a, 0.0), 1.6, jaw=self.jaw(gap_open))
        p0 = np.r_[mid[:2], z_pre]
        self.play_tool(lambda s: p0 + min_jerk(s) * (mid - p0), lambda s: R, 1.0, tool_fn=lambda s: tool(gap_open))
        g1 = max(width - SQUEEZE, GAP_MIN)
        gfn = lambda s: gap_open + min_jerk(s / close_s) * (g1 - gap_open)
        self.play_tool(lambda s: mid, lambda s: R, close_s, jaw_fn=lambda s: self.jaw(gfn(s)),
                       tool_fn=lambda s: tool(max(gfn(s), self.gap())))
        # the fingers stop on the part, wherever that is: keep the pads level by the measured gap, not the planned one
        self.play_tool(lambda s: mid, lambda s: R, 0.3, tool_fn=lambda s: tool(self.gap()))
        gap = self.gap()
        self._h = max(gap, 0.0) / 2                       # latched: the TCP is finger A's face on the part
        thr = g1 + GRASP_MARGIN
        if check_before_lift and not gap > thr:
            return Grasp(False, False, gap, None, self.tcp(), R, width, gap_open)
        g_tcp = self.tcp()
        self.move_line(g_tcp + [0, 0, lift], R, lift_s)
        self.hold(0.2)
        gap = self.gap()
        track = self.tracking_error() if track_max is not None else None
        closed = gap > thr
        return Grasp(closed and (track_max is None or track < track_max), closed, gap, track, g_tcp, R, width,
                     gap_open)

    # ---------------------------------------------------------------- contact
    def servo_effort(self):
        return np.zeros(6)                                # no integral term: gravity is compensated

    def relax(self, R, effort=None, T=0.3):
        """Command the measured horizontal position at the commanded height: the sideways force goes to zero."""
        a, _, _ = self._ik(np.r_[self.tcp_measured()[:2], self.tcp()[2]], R, self._arm.a_des,
                           self._tool(self._arm.jaw_des))
        self.move_joints(self._pack(a, 0.0), T)

    def insert(self, *a, **kw):
        self._inserting = True
        try:
            return super().insert(*a, **kw)
        finally:
            self._inserting = False

    def descend_compliant(self, xy, z_from, z_to, T, R, h_fn, admittance=True, push_max=None):
        """As the contract, on the wrist force sensor: sideways the command moves with the force; the descent waits
        while the part presses down with more than F_GUARD, and is 'held up' after JAM_T of waiting."""
        self._budget(T)
        arm, tool = self._arm, self._tool(self._arm.jaw_des)
        n = max(1, int(round(T / arm.ctrl_dt)))
        F0, F = arm.force(), np.zeros(3)
        off, worst, wait, i = np.zeros(2), 0.0, 0, 0
        a = arm.a_des.copy()
        p, th, spiral = np.r_[xy, z_from], 0.0, np.zeros(2)
        while i < n:
            if F[2] > F_GUARD:
                wait += 1
                if wait * arm.ctrl_dt > JAM_T:
                    if p[2] <= z_to + 0.003:
                        break                             # resting on its seat
                    if self._inserting:
                        return False, p, off, worst       # insert() backs up and searches itself
                    th = 0.0 if not admittance else th + SPIRAL_V * arm.ctrl_dt / max(SPIRAL_PITCH, SPIRAL_PITCH * th / 6.283)
                    rad = SPIRAL_PITCH * th / 6.283       # held up: slide in a spiral under the same press
                    if not admittance or rad > ADMIT_MAX:
                        return False, p, off, worst
                    spiral = rad * np.array([np.cos(th), np.sin(th)])
            else:
                wait, i = 0, i + 1
            p = np.r_[np.asarray(xy) + off + spiral, z_to + (z_from - z_to) * h_fn(i / n)]
            a, _, _ = self._ik(p, R, a, tool)
            arm.tick(a, arm.jaw_des)
            F = 0.7 * F + 0.3 * (arm.force() - F0)
            worst = max(worst, self.tracking_error())
            f = np.linalg.norm(F[:2])
            if admittance and f > F_DEAD and th == 0:
                off = off + ADMIT * F[:2] * (1 - F_DEAD / f)
                if np.linalg.norm(off) > ADMIT_MAX:
                    off = off * ADMIT_MAX / np.linalg.norm(off)
        return True, p, off + spiral, worst


# fixed configurations (arm joints), found by IK once: elbow up, tool down
A_SEED = np.zeros(6)
A_HOME = np.zeros(6)
ROLL0 = 0.0


def _configure():
    """The seed (tool down 0.6 m ahead of the base, elbow up, closing axis along x) and home configurations."""
    global A_SEED, A_HOME, ROLL0
    k = object.__new__(Arm)
    k.mk = _arm_spec().compile()
    k.dk = mujoco.MjData(k.mk)
    k.sid = k.mk.site('attachment_site').id
    k.lo, k.hi = k.mk.jnt_range[:, 0], k.mk.jnt_range[:, 1]
    R = topdown_R(0.0) @ F2C.T
    best = None
    for pan in np.radians(np.arange(-180, 180, 30)):
        for w2 in (-1.57, 1.57):
            for w3, lift, elbow in [(w, *le) for w in (-1.57, 0, 1.57, 3.14) for le in ((-1.4, 1.9), (-1.8, -1.9))]:
                a = k.ik(np.array([BASE_XY[0] + 0.6, BASE_XY[1], 0.25]), R, [pan, lift, elbow, -2.0, w2, w3], 300, 0.25)
                p, Rx = k.flange(a)
                if np.linalg.norm(p - [BASE_XY[0] + 0.6, BASE_XY[1], 0.25]) > 1e-3 or np.linalg.norm(rot_err(R, Rx)) > 0.01:
                    continue
                # wrist branch: wrist 1 farther out than the tool, so that it goes above, not below, a tool pitched
                # to point outwards (the other branch put wrist 2 on the table in pour and rack: first calibration)
                if (k.dk.xpos[k.mk.body('wrist_2_link').id][0] < p[0] + 0.02) if WRIST_OUT else (
                        k.dk.xpos[k.mk.body('wrist_2_link').id][0] > p[0] - 0.02):
                    continue
                # shoulder branch: the forearm (13 cm beside the shoulder-tool line) on the side away from the camera
                if (k.dk.xpos[k.mk.body('wrist_1_link').id][1] - BASE_XY[1]) * ARM_SIDE < 0:
                    continue
                cost = np.abs(np.asarray(a)[[0, 5]]).sum() - 20 * k.dk.xpos[k.mk.body('forearm_link').id][2]
                if best is None or cost < best[0]:
                    best = cost, a
    A_SEED = best[1]
    ROLL0 = float(A_SEED[5])
    a0 = A_SEED.copy()
    ph = np.array(HOME_FLANGE)
    a0[0] += np.arctan2(ph[1] - BASE_XY[1], ph[0] - BASE_XY[0])
    A_HOME = k.ik(ph, R, a0, 500, 0.25)
    p, _ = k.flange(A_HOME)
    assert np.linalg.norm(p - ph) < 1e-3, ('home not reachable', p, ph)


WRIST_OUT = True
ARM_SIDE = 1                          # +1: the forearm on the +y side (the camera stands at y = -0.30)
HOME_FLANGE = (-0.19, -0.24, 0.42)     # nothing of the arm in the view (home_scan.py), high enough to swing over parts
_configure()


def start_sim(model, recorder=None):
    from sim.perception import Camera
    d = mujoco.MjData(model)
    d.qpos[:6] = A_HOME
    d.ctrl[:6] = A_HOME
    mujoco.mj_forward(model, d)
    arm = Arm(model, d)
    if recorder:
        arm.hooks.append(recorder.hook)
        recorder.begin(model, d, arm)
    return d, arm, Camera(model, 'cam')


def home_vector():
    q = np.empty(7)
    q[:5] = A_HOME[API]
    q[4] -= ROLL0
    t = gripper_table()
    q[5], q[6] = np.interp(0.05, t[::-1, 1], t[::-1, 0]), A_HOME[4]
    return q


def profile():
    """The robot constants the library and the kit's skills read, by module (what a robot file should hold)."""
    gaps = np.linspace(0, GAP_MAX, 18)
    h = home_vector()
    tcp_local = np.array([0.0, 0.0, -0.15])        # TCP from the wrist's roll axis (used for the 5-axis tilt plane)
    return {
        'actions': dict(PAD_HALF_H=PAD_HALF_H, TCP_LOCAL=tcp_local, HOME=h),
        'actions.robot': dict(PAD_HALF_H=PAD_HALF_H, TCP_LOCAL=tcp_local, HOME=h),
        'actions2.watch': dict(SQUEEZE=SQUEEZE),
        'actions2.skills': dict(PAD_HALF_H=PAD_HALF_H, TCP_LOCAL=tcp_local, _GAP=gaps, _CEN=gaps / 2, _WID=gaps),
        'lib5': dict(PAD_HALF_H=PAD_HALF_H, PAD_HALF_W=PAD_HALF_W, TCP_LOCAL=tcp_local, HOME=h, ARM_HOME=h[:5],
                     _ARM_KEYS=(np.zeros(0, np.int64), 0.004)),
    }
ROBOT = UR5eRobot
