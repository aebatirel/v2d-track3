"""Any arm with a two-finger gripper behind the robot contract (CONTRACT.md), with moves that flow into each other: the
UR5e layer (ur5e.py, ur5e_smooth.py; read their docstrings for the ideas) with every robot-specific number and name moved into a
data object `C`. A robot is a module that fills C and calls use(C) (ur5e_data.py, panda.py). One robot per process.

C holds: N arm joints; API, REST (which arm joints fill slots 0-4 and 6... of the joint vector), ROLL0; A_SEED, A_HOME (joints);
BASE_XY; arm_spec(), base_spec(center); ROOT, HAND_ROOT, HAND_VERTS; F2C; KD_KP; JAW_ACT, JAW_JOINTS, JAW_POSE, CTRL_PER_JAW, TABLE (jaw
value, gap, pad depth); PAD_HALF_H, PAD_HALF_W, GAP_MAX, GAP_MIN, SQUEEZE, RISE_Z; DQ_MAX, DQ_PATH, DQ_SUM (per joint, rad/s), DQ_FREE (per joint and jaw),
STILL; POSTURE (pull of a spare joint towards A_SEED)."""
import os
import mujoco
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree
from types import SimpleNamespace

from actions.robot import GRASP_MARGIN, JAM_T, TRACK_MAX, Grasp, Robot
from sim.control import min_jerk, rot_err
from sim.perception import table_heights
from sim.pick_place import CAM_NOMINAL
from sim.tasks_common import RCAL

C = SimpleNamespace()
F_GUARD, F_DEAD, ADMIT, ADMIT_MAX = 6.0, 0.8, 1.0e-4, 0.004      # N, N, m per N per tick, m: descend_compliant
YIELD_GRIP = 1.5
AFTER_T, AFTER_SLOW = 0.6, 3                                   # s; extra ticks per step of the path
FELT_ALL = 4.0                                                 # push_until: this many times the limit stops it however slowly it came
LAG = 8                                                        # ticks: push_until in any direction feels the change over this time
CHECK_BACK, CHECK_IN = 0.003, 0.001                            # m behind and past the spot of a suspected touch
CHECK_MOVE, CHECK_WAIT, CHECK_MEAN, CHECK_MOST = 20, 4, 6, 5   # ticks to move, to settle, to average; rounds
KNOCK, FALSE_UP, LIM_MOST = 2.0, 1.2, 3.0                      # times the limit: a jump within 2 ticks that needs no check; how a false touch raises the limit, at most to
CHECK_REAL, CHECK_FREE = 1.4, 0.7                              # times the limit: surely a touch; surely none
AIR = 0.2, 2.0                                                # s: free air, to zero the feeling and to learn how wrong it is
DEAD_SURE = 1.5                                                # descend_compliant: the same for giving way sideways (F_DEAD)
GUARD_SURE, GUARD_MOST = 2.5, 15.0                             # descend_compliant: the same for its limit F_GUARD
SURE, SURE_MOST = 4.0, 30.0                                   # the reflex starts at least at this many times the doubt, N at most
SELF_MIN, SELF_ROT, SELF_SHIFT = 300, 0.6, 0.004               # SelfCal: fewest points on the robot; how far off the calibration may be (deg, m; 1 sigma)
SELF_NOISE, SELF_SHARE = 0.003, 10.0                           # m, noise of one point; neighbours are not independent: so many count as one
SINK_N = 5.0                                                   # N more or less at the hand at which it sinks no further while letting go
TURN_STARTS, TURN_STEP = 40, 0.15                             # plan_turn: arm positions tried for the last pose; rad between neighbours of the path
DIP = 0.010                                                    # m a joint move may take the hand below the lower of its two ends (matters below C.DIP_LOW)
PATH_MISS = 0.003                                              # m off its path at which a step is looked at twice, and another elbow is tried
SELF_JUMP = 0.1                                                # rad between two ticks of a path
SELF_STOP = 0.5                                                # share of C.SELF_FREE below which a step that brings own links nearer is not taken
SELF_BAND, SELF_GAIN, SELF_STEP, SELF_OK = 0.010, 0.2, 0.002, 0.7      # m beyond C.SELF_FREE from where own links slow down; share of the rest per step; m per step back out; share of it that still counts as free
YIELD_WAIT = 8        # ticks the path waits, at each of its steps, for the push to end
BACK_MAX = 0.08      # rad/s: how fast it comes back to the path
YIELD_GAIN, YIELD_MAX, YIELD_BACK = 0.8, 0.25, 0.99          # share of the excess taken back per tick; rad; what is left of it per tick once free
SPIRAL_PITCH, SPIRAL_V = 0.001, 0.015                            # m per turn, m/s
BLEND_FREE, BLEND_HELD, BLEND_NEAR = 0.015, 0.008, 0.003         # m
SETTLE_MAX, HOVER, STILL_TICKS, READ, DOWN = 0.5, 0.2, 3, 10, 0.002
STRETCH_MAX, T_MIN = 2.5, 0.4
VIEW = (-0.10, 0.40, -0.30, 0.30)
SKIN = 0.012
KEEP_OFF = 5.0                                                    # pull away from the last tenth of a joint's range
DDQ_SHARE = 0.9                                                   # of the maker's acceleration limit, for one move alone
ROOM = 0.10                                                       # rad to the nearest joint end wanted when choosing a pose
DRIFT = 0.4                                                       # rad/s: a spare joint's drift on a path


def _by_gap():
    """(gap, jaw value, pad depth) with the gap increasing, whichever way the jaw value runs."""
    t = C.TABLE if C.TABLE[-1, 1] > C.TABLE[0, 1] else C.TABLE[::-1]
    return t[:, 1], t[:, 0], t[:, 2]


def _self_pairs(m):
    """The pairs of the arm's own collision shapes that are not on the same or on neighbouring links, and the sum of their radii."""
    G, w, up = [g for g in range(m.ngeom) if m.geom_contype[g] or m.geom_conaffinity[g]], m.body_weldid, m.body_parentid
    tips = [m.body(int(m.geom_bodyid[g])).name.endswith('finger') for g in range(m.ngeom)]
    body = lambda g: w[m.geom_bodyid[g]]
    P = [(a, b) for i, a in enumerate(G) for b in G[i + 1:] if body(a) != body(b) and w[up[body(a)]] != body(b) and w[up[body(b)]] != body(a) and not tips[a] and not tips[b]]
    A, B = np.array(P).T
    return A, B, m.geom_rbound[A] + m.geom_rbound[B]


class Arm:
    """The simulated arm: kinematics of the flange (on an arm-only model), and tick(): one 10 ms servo command.
    Every motion is a sequence of ticks; none has to start or end at rest."""

    def __init__(self, model, data, ctrl_dt=0.01):
        self.m, self.d, self.ctrl_dt = model, data, ctrl_dt
        self.n_sub = int(round(ctrl_dt / model.opt.timestep))
        self.mk = C.arm_spec().compile()
        self.dk = mujoco.MjData(self.mk)
        self.sid = self.mk.site('attachment_site').id
        self.lo, self.hi = self.mk.jnt_range[:C.N, 0], self.mk.jnt_range[:C.N, 1]
        self.free = float(getattr(C, 'SELF_FREE', 0.0) or 0.0) if C.N > 6 else 0.0      # m the arm keeps between its own links (0: does not look)
        self.pairs = _self_pairs(self.mk) if self.free else ()
        self.table = C.TABLE
        self.by_gap = _by_gap()
        self.act = model.actuator(C.JAW_ACT).id
        self.jq = [model.jnt_qposadr[model.joint(j).id] for j in C.JAW_JOINTS]
        self.fs = model.sensor('wrist_force').adr[0]
        self.a_des = data.qpos[:C.N].copy()
        self.jaw_des = float(np.mean(data.qpos[self.jq]))
        self.t, self.hooks = 0.0, []
        self._noise, self._bias, self._felt, self._late = float(getattr(C, 'FORCE_NOISE', None) or 0), None, np.zeros(C.N), np.zeros(C.N)
        self._ngen = np.random.default_rng(int(1e6 * np.abs(data.qpos).sum()) % (2 ** 32))      # its own numbers: the camera's stay the same
        self._air, self._tare, self._sig = [], np.zeros(C.N), np.zeros(C.N)      # what it feels in free air at the start: zero, and what is left of it
        self._pushing, self._touched, self.careful = False, -9.0, False      # careful: the move on top is slow and feels its way already
        self._tau, self._off, self._kp, self.gave_way = np.zeros(C.N), np.zeros(C.N), model.actuator_gainprm[:C.N, 0].copy(), [0.0, 0.0]
        self._site = model.site('attachment_site').id

    def flange(self, a):
        self.dk.qpos[:C.N] = a
        mujoco.mj_kinematics(self.mk, self.dk)
        return self.dk.site_xpos[self.sid].copy(), self.dk.site_xmat[self.sid].reshape(3, 3).copy()

    def _closest(self, far):
        """(m, how it changes with the joints) of the two own links nearest to each other at the pose self.dk holds; (far, None) if none is nearer."""
        m, d, best, ft = self.mk, self.dk, (far, None), np.zeros(6)
        A, B, reach = self.pairs
        for i in np.flatnonzero(np.linalg.norm(d.geom_xpos[A] - d.geom_xpos[B], axis=1) < reach + far):
            r = mujoco.mj_geomDistance(m, d, int(A[i]), int(B[i]), far, ft)
            if r < best[0]:
                best = r, (int(A[i]), int(B[i]), ft.copy())
        if best[1] is None:
            return best
        a, b, w = best[1]
        n = (w[3:] - w[:3]) * (1 if best[0] >= 0 else -1)
        if np.linalg.norm(n) < 1e-9:
            return best[0], None
        n, ja, jb = n / np.linalg.norm(n), np.zeros((3, m.nv)), np.zeros((3, m.nv))
        mujoco.mj_jac(m, d, ja, None, w[:3], int(m.geom_bodyid[a]))
        mujoco.mj_jac(m, d, jb, None, w[3:], int(m.geom_bodyid[b]))
        return best[0], n @ (jb - ja)[:, :C.N]

    def self_room(self, a, far=0.05):
        """m between the two own links nearest to each other at the arm joints a (at most far)."""
        if not self.free:
            return far
        self.dk.qpos[:C.N] = a[:C.N]
        mujoco.mj_kinematics(self.mk, self.dk)
        A, B, reach = self.pairs
        return min([far] + [mujoco.mj_geomDistance(self.mk, self.dk, int(A[i]), int(B[i]), far, None)
                            for i in np.flatnonzero(np.linalg.norm(self.dk.geom_xpos[A] - self.dk.geom_xpos[B], axis=1) < reach + far)])

    def _apart(self, a, off):
        """As much of the reflex's way `off` as leaves the arm's own links SELF_OK of their room (all of it if it does not bring them nearer)."""
        need = min(SELF_OK * self.free, self.self_room(a))
        if self.self_room(a + off) >= need:
            return off
        lo, hi = 0.0, 1.0
        for _ in range(6):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if self.self_room(a + mid * off) >= need else (lo, mid)
        return lo * off

    def may_go(self, a, b):
        """Straight in the joints from a to b without pressing on its own links (or at least away from them)."""
        if not self.free:
            return True
        n = max(1, int(np.ceil(np.abs(b - a).max() / 0.05)))
        rooms = [self.self_room(a + (b - a) * i / n) for i in range(1, n + 1)]
        return min(rooms) >= SELF_STOP * self.free or min(rooms) > self.self_room(a)

    def ik(self, p, R, a0, iters, w_rot, lam=1e-4, drift=None):
        """drift (a spare joint only): None, choosing a pose: pulled to the posture at every step. A number, on a path
        that is being driven: at most that much (rad) towards it, so that the command stays smooth."""
        a = np.array(a0, float)
        if drift and C.N > 6:
            n = self._null(a, w_rot, lam)
            a = np.clip(a + n * min(C.POSTURE, drift / max(np.linalg.norm(n), 1e-9)), self.lo, self.hi)
        jp, jr = np.zeros((3, self.mk.nv)), np.zeros((3, self.mk.nv))
        for _ in range(iters):
            self.dk.qpos[:C.N] = a
            mujoco.mj_kinematics(self.mk, self.dk)
            mujoco.mj_comPos(self.mk, self.dk)
            e = np.r_[p - self.dk.site_xpos[self.sid], w_rot * rot_err(R, self.dk.site_xmat[self.sid].reshape(3, 3))]
            tight = 0.05 if C.N > 6 and drift is not None else 1.0      # on a path a tick's step is about 1e-4 itself
            near = self._closest(self.free + SELF_BAND) if self.free else (1.0, None)
            if np.linalg.norm(e[:3]) < 1e-4 * tight and np.linalg.norm(e[3:]) < 1e-3 * w_rot * tight and (near[1] is None or near[0] > self.free - 0.0005):
                break
            mujoco.mj_jacSite(self.mk, self.dk, jp, jr, self.sid)
            J = np.r_[jp, w_rot * jr][:, :C.N]
            if C.N > 6:
                da = self._step7(a, J, e, lam, drift is None)
                if near[1] is not None:                         # its own links come no nearer than self.free, and near that slowly (velocity damper)
                    least = min(SELF_STEP, SELF_GAIN * (self.free - near[0]))
                    if near[1] @ da < least:
                        da = self._step7(a, np.vstack([J, near[1]]), np.r_[e, least], lam, drift is None)
                        da *= min(1.0, 0.4 / max(np.linalg.norm(da), 1e-9))
                        for _ in range(3):                      # joint ends first, then its own links, then the hand: rather off its place than against itself
                            da = np.clip(a + da, self.lo, self.hi) - a
                            short = least - near[1] @ da
                            can = np.where(near[1] > 0, a + da < self.hi - 1e-6, a + da > self.lo + 1e-6)
                            g = near[1] * can
                            if short <= 1e-6 or g @ g < 1e-9:
                                break
                            da = da + g * short / (g @ g)
            else:
                da = J.T @ np.linalg.solve(J @ J.T + lam * np.eye(6), e)
            n = np.linalg.norm(da)
            if n > 0.4:
                da *= 0.4 / n
            a = np.clip(a + da, self.lo, self.hi)
        return a

    def _step7(self, a, J, e, lam, pull):
        """One step of an arm with a spare joint. A joint that would pass its end stops there, and the others make up for
        it (clipping alone leaves the hand short although six joints are still free)."""
        da, free, w = np.zeros(C.N), np.ones(C.N, bool), np.ones(C.N) if pull else self._ease(a)
        post = self._pull(a) * C.POSTURE if pull else np.zeros(C.N)
        for _ in range(3):
            K = J[:, free]
            Kw = w[free, None] * K.T
            A = K @ Kw + lam * np.eye(len(J))
            left = e - J[:, ~free] @ da[~free]
            da[free] = Kw @ np.linalg.solve(A, left) + post[free] - Kw @ np.linalg.solve(A, K @ post[free])
            out = free & ((a + da > self.hi) | (a + da < self.lo))
            if not out.any() or free.sum() - out.sum() < len(J) - 1:
                break
            da[out] = np.clip(a + da, self.lo, self.hi)[out] - a[out]
            free &= ~out
        return da

    def _ease(self, a):
        """A joint's share of the work: 1, falling smoothly to 0.01 as it nears its end (weighted least-norm, Chan and Dubey
        1995), so that it slows down before its end instead of stopping there."""
        u = np.abs((a - self.lo) / ((self.hi - self.lo) / 2) - 1)
        return np.maximum(0.01, 1 / (1 + 10 * (np.maximum(0, u - 0.8) / np.maximum(1 - u, 1e-3)) ** 2))

    def _pull(self, a):
        """Where the spare joint should take the arm: towards the chosen posture, and away from joint ends."""
        half = (self.hi - self.lo) / 2
        u = (a - self.lo) / half - 1                              # -1 .. 1 over the joint's range
        return np.r_[0.0, C.A_SEED[1:] - a[1:]] - KEEP_OFF * half * np.sign(u) * np.maximum(0, np.abs(u) - 0.8)

    def _null(self, a, w_rot, lam):
        jp, jr = np.zeros((3, self.mk.nv)), np.zeros((3, self.mk.nv))
        self.dk.qpos[:C.N] = a
        mujoco.mj_kinematics(self.mk, self.dk)
        mujoco.mj_comPos(self.mk, self.dk)
        mujoco.mj_jacSite(self.mk, self.dk, jp, jr, self.sid)
        J, post = np.r_[jp, w_rot * jr][:, :C.N], self._pull(a)
        Jw = self._ease(a)[:, None] * J.T
        return post - Jw @ np.linalg.solve(J @ Jw + lam * np.eye(6), J @ post)

    def gap_of(self, jaw):
        return float(np.interp(jaw, self.table[:, 0], self.table[:, 1]))

    def jaw_of(self, gap):
        return float(np.interp(gap, *self.by_gap[:2]))

    def depth(self, gap):
        return float(np.interp(gap, self.by_gap[0], self.by_gap[2]))

    def jaw_now(self):
        return float(np.mean(self.d.qpos[self.jq]))

    def force(self):
        """Force the world applies to the hand (world frame, N), from the wrist sensor (offset not removed)."""
        if self._noise:
            return self._hand_force(self._felt - self._tare)
        R = self.d.site_xmat[self.m.site('attachment_site').id].reshape(3, 3)
        return -R @ self.d.sensordata[self.fs:self.fs + 3]

    def tick(self, a, jaw):
        """One step of the path. While the arm pushes too hard the path waits here (up to YIELD_WAIT ticks) and the reflex takes the push away."""
        self._one(a, jaw)
        for _ in range(YIELD_WAIT):
            if not self._pushing:
                break
            self._one(self.a_des, jaw)
        if self.t - self._touched < AFTER_T and not self.careful:              # after a touch it goes on slowly for a while: it may touch again
            for _ in range(AFTER_SLOW):
                self._one(self.a_des, jaw)

    def _one(self, a, jaw):
        vel = (a - self.a_des) / self.ctrl_dt
        was = self._off
        off = self._yield()
        if self.free and np.any(self._off):                      # nor does it give way into its own links
            off = self._off = self._apart(a, self._off)
        self.d.ctrl[:C.N] = a + off + C.KD_KP * (vel + (self._off - was) / self.ctrl_dt)
        self.d.ctrl[self.act] = jaw * C.CTRL_PER_JAW
        self.a_des, self.jaw_des = np.array(a, float), float(jaw)
        for _ in range(self.n_sub):
            mujoco.mj_step(self.m, self.d)
        self.t += self.ctrl_dt
        if self._noise:
            self._feel()
        for h in self.hooks:
            h(self)

    def _hand_force(self, tau):
        """The force at the hand (world frame, N) that would explain the outside torques tau."""
        jp, jr = np.zeros((3, self.m.nv)), np.zeros((3, self.m.nv))
        mujoco.mj_jacSite(self.m, self.d, jp, jr, self._site)
        J = np.r_[jp, jr][:, :C.N]
        return np.linalg.solve(J @ J.T + 1e-4 * np.eye(6), J @ tau)[:3]

    def _feel(self):
        """The outside torques as a Franka would report them (PLAN amendment 12): wrong by a constant, a slow wander, a part against
        the motion and noise, times self._noise; one tick late and low-pass filtered."""
        k, dt, g = self._noise, self.ctrl_dt, self._ngen
        if self._bias is None:
            self._bias, self._wander = 0.35 * g.standard_normal(C.N), 0.35 * g.standard_normal(C.N)
        self._wander = self._wander + (-self._wander * dt / 0.5 + 0.35 * np.sqrt(2 * dt / 0.5) * g.standard_normal(C.N))
        v = self.d.qvel[:C.N]
        raw = self.d.qfrc_constraint[:C.N] + k * (self._bias + self._wander - 0.2 * np.tanh(v / 0.02) + 0.055 * g.standard_normal(C.N))
        self._felt = self._felt + (dt / (dt + 0.02)) * (self._late - self._felt)
        self._late = raw
        if self._air is not None:                    # the first seconds: nothing is touched yet
            if self.t > AIR[0]:
                self._air.append(self._felt.copy())
            if self.t >= AIR[1]:
                A = np.array(self._air)
                self._tare, self._sig, self._air = A.mean(0), A.std(0), None

    def doubt(self):
        """N: how wrong the force at the hand typically is in this posture, from what each joint felt in free air."""
        if not self._sig.any():
            return 0.0
        jp, jr = np.zeros((3, self.m.nv)), np.zeros((3, self.m.nv))
        mujoco.mj_jacSite(self.m, self.d, jp, jr, self._site)
        J = np.r_[jp, jr][:, :C.N]
        M = np.linalg.solve(J @ J.T + 1e-4 * np.eye(6), J)[:3]
        return float(np.sqrt((M ** 2 @ self._sig ** 2).sum()))

    def _yield(self):
        """The reflex under every move (C.YIELD_N, None: off): while the arm pushes on something with more than that, its command
        (gripping: YIELD_GRIP times the grip's force, if that is more) gives way by the joint torques it feels from outside; without contact it comes back to the path."""
        if getattr(C, 'YIELD_N', None) is None:
            return 0.0
        m, d = self.m, self.d
        self._tau = self._felt - self._tare if self._noise else d.qfrc_constraint[:C.N].copy()
        F = self._hand_force(self._tau)
        f, lim = float(np.linalg.norm(F)), min(max(C.YIELD_N, SURE * self.doubt()), SURE_MOST)
        squeeze = (self.gap_of(self.jaw_now()) - self.gap_of(self.jaw_des)) > 0.001
        if squeeze:                                  # its own grip on something that stands fast must not make it give way
            lim = max(lim, YIELD_GRIP * m.actuator_forcerange[self.act, 1] / C.ACT_PER_N)
        self._pushing = f > lim and not squeeze
        if f > lim:
            self._touched = self.t
            step = YIELD_GAIN * (1 - lim / f) * self._tau / self._kp
            self._off = np.clip(self._off + step, -YIELD_MAX, YIELD_MAX)
            self.gave_way = [self.gave_way[0] + self.ctrl_dt, max(self.gave_way[1], float(np.abs(self._off).max()))]
        elif f < 0.5 * lim:
            back = self._off * (1 - YIELD_BACK)
            self._off = self._off - back * min(1.0, BACK_MAX * self.ctrl_dt / max(np.abs(back).max(), 1e-12))
        return self._off

    def hold(self, T, jaw=None):                      # used by the scoring code (STAND_S)
        for _ in range(int(round(T / self.ctrl_dt))):
            self.tick(self.a_des, self.jaw_des if jaw is None else jaw)


def _rotvec(v):
    q, R = np.zeros(4), np.zeros(9)
    n = np.linalg.norm(v)
    mujoco.mju_axisAngle2Quat(q, v / max(n, 1e-12), n)
    mujoco.mju_quat2Mat(R, q)
    return R.reshape(3, 3)


def _surface(V, F, spacing):
    """The corners of a mesh and points over its faces, one per spacing x spacing."""
    a, u, v = V[F[:, 0]], V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]
    area, rng = np.linalg.norm(np.cross(u, v), axis=1) / 2, np.random.default_rng(0)
    n = max(10, int(area.sum() / spacing ** 2))
    i, (s, t) = rng.choice(len(F), n, p=area / area.sum()), rng.random((2, n))
    over = s + t > 1
    s[over], t[over] = 1 - s[over], 1 - t[over]
    return np.vstack([V, a[i] + s[:, None] * u[i] + t[:, None] * v[i]])


class TwoFinger(Robot):
    """The contract's calls. Inherits look, show, log, report, checkpoint, follow_points, lift, release, insert."""

    def __init__(self, arm, cam, data, rng, **kw):
        super().__init__(arm, cam, data, rng, **kw)
        self._h = None                 # latched half gap while a part is held (and until the hand goes home)
        self._play = 0.0
        self._hp = None
        self._inserting = False

    # ---------------------------------------------------------------- joint vector, TCP
    def _pack(self, a, jaw):
        return np.r_[a[C.API[:4]], a[C.API[4]] - C.ROLL0, jaw, a[C.REST]]

    def _arm_of(self, q):
        q = np.asarray(q, float)
        a = self._arm.a_des.copy()
        a[C.API] = q[:5]
        a[C.API[4]] += C.ROLL0
        if len(q) > 6:
            a[C.REST] = q[6:]
        return a

    def _tool(self, jaw):
        """(h, depth) of the TCP for a jaw value, or the latched ones."""
        gap = 2 * self._h if self._h is not None else self._arm.gap_of(jaw)
        return gap / 2, self._arm.depth(gap)

    def _fk(self, a, tool):
        pf, Rf = self._arm.flange(a)
        R = Rf @ C.F2C
        return pf - R[:, 2] * tool[1] - R[:, 0] * tool[0], R

    def _next(self, p, R, a, tool, w_rot=0.25, drift=0.0):
        """The arm joints for the next tick of a path: (joints, m off the path, held back). It stands (held back) rather than press on its own links or take the
        hand farther off the path than standing does: at a joint's end the solver can come back with something far away."""
        b, ep, er = self._ik(p, R, a, tool, w_rot=w_rot, drift=drift)
        if not self._arm.free:
            return b, ep, False
        off = lambda x: float(np.linalg.norm(np.asarray(p, float) - self._fk(x, tool)[0]))
        jump = np.abs(b - a).max() > SELF_JUMP
        if ep > PATH_MISS or jump:
            stay = off(a)
            if ep > stay + 0.0005 or jump and max(off(a + (b - a) * u) for u in (0.25, 0.5, 0.75)) > stay + 0.010:
                return a, stay, True
        return (b, ep, False) if self._arm.may_go(a, b) else (a, off(a), True)

    def _ik(self, p, R, a0, tool, iters=80, w_rot=0.25, drift=None):
        R = np.asarray(R, float)
        pf = np.asarray(p, float) + R[:, 0] * tool[0] + R[:, 2] * tool[1]
        a = self._arm.ik(pf, R @ C.F2C.T, a0, iters, w_rot, drift=drift)
        x, Rx = self._fk(a, tool)
        return a, float(np.linalg.norm(p - x)), float(np.linalg.norm(rot_err(R, Rx)))

    @property
    def q(self):
        return self._pack(self._arm.a_des, self._arm.jaw_des)

    def tcp(self):
        return self._fk(self._arm.a_des, self._tool(self._arm.jaw_des))[0]

    def tcp_measured(self):
        return self._fk(self._d.qpos[:C.N].copy(), self._tool(self._arm.jaw_des))[0]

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
        a = C.A_SEED.copy()
        a[0] += np.arctan2(p[1] - C.BASE_XY[1], p[0] - C.BASE_XY[0])
        return self._pack(a, self._arm.jaw_of(0.05))

    def hand_points(self, q):
        if self._hp is None:
            m = self._arm.m
            root = m.body(C.HAND_ROOT).id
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
                    if getattr(C, 'HAND_SPACING', None):         # corners alone leave a flat palm empty: points all over it
                        F = m.mesh_face[m.mesh_faceadr[k]:m.mesh_faceadr[k] + m.mesh_facenum[k]]
                        loc = _surface(V, F, C.HAND_SPACING)
                    else:
                        loc = V[np.linspace(0, len(V) - 1, min(C.HAND_VERTS, len(V))).astype(int)]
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
        """Scratch state with the arm at q and the fingers' joints at their share (C.JAW_POSE) of the jaw value."""
        m = self._arm.m
        d.qpos[:C.N] = self._arm_of(q)
        for name, k in C.JAW_POSE:
            d.qpos[m.jnt_qposadr[m.joint(name).id]] = k * q[5]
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
            self._arm.tick(np.array([np.interp(s, t, A[:, k]) for k in range(C.N)]),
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
            a, ep, _ = self._ik(p_fn(s), R_fn(s), a, tool if tool_fn is None else tool_fn(s), w_rot=w_rot,
                                drift=DRIFT * self._arm.ctrl_dt * np.sin(np.pi * i / n) ** 2)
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
        if R[2, 2] > 0.8 or p[2] > C.RISE_Z:
            return
        to = np.r_[p[:2], C.RISE_Z]
        for z in np.linspace(p[2], C.RISE_Z, 6)[1:]:
            if self._ik(np.r_[p[:2], z], R, self._arm.a_des, self._tool(self._arm.jaw_des), 150)[1] > 0.004:
                return                                    # out of reach that way: fold away directly
        self.move_line(to, R, max(0.6, (C.RISE_Z - p[2]) / 0.25))

    def home(self, T=1.5, settle=0.4):
        self._rise()
        self.move_joints(self._pack(C.A_HOME, 0.0), T, jaw=self._arm.jaw_of(0.05))
        self._h, self._play = None, 0.0
        self.hold(settle)

    def open(self, gap, T=0.3):
        gap = min(gap, C.GAP_MAX)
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
        gap_open = min(gap_open, C.GAP_MAX)
        z_pre = self.fk(q_pre)[0][2]
        self._h, self._play = None, 0.0
        tool = lambda gap: (0.0, self._arm.depth(gap))
        a, _, _ = self._ik(np.r_[mid[:2], z_pre], R, self._arm_of(q_pre), tool(gap_open), 150)
        self.move_joints(self._pack(a, 0.0), 1.6, jaw=self.jaw(gap_open))
        p0 = np.r_[mid[:2], z_pre]
        self.play_tool(lambda s: p0 + min_jerk(s) * (mid - p0), lambda s: R, 1.0, tool_fn=lambda s: tool(gap_open))
        g1 = max(width - C.SQUEEZE, C.GAP_MIN)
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
        return np.zeros(C.N)                              # no integral term: gravity is compensated

    def relax(self, R, effort=None, T=0.3):
        """Command the measured horizontal position at the commanded height: the sideways force goes to zero."""
        a, _, _ = self._ik(np.r_[self.tcp_measured()[:2], self.tcp()[2]], R, self._arm.a_des,
                           self._tool(self._arm.jaw_des), drift=0.0)
        # the measured place holds what the reflex gave way already: from here it is part of the command, not added to it once more
        self._arm.a_des, self._arm._off = self._arm.a_des + self._arm._off, np.zeros(C.N)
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
            if F[2] > min(max(F_GUARD, GUARD_SURE * arm.doubt()), GUARD_MOST):      # not on what it only thinks it feels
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
            a, _, _ = self._next(p, R, a, tool)
            arm.tick(a, arm.jaw_des)
            F = 0.7 * F + 0.3 * (arm.force() - F0)
            worst = max(worst, self.tracking_error())
            f = np.linalg.norm(F[:2])
            dead = max(F_DEAD, DEAD_SURE * arm.doubt())      # it must not drift with what it only thinks it feels
            if admittance and f > dead and th == 0:
                off = off + ADMIT * F[:2] * (1 - dead / f)
                if np.linalg.norm(off) > ADMIT_MAX:
                    off = off * ADMIT_MAX / np.linalg.norm(off)
        return True, p, off + spiral, worst


class Skin:
    """Points over the surface of the robot's own visual meshes, to remove the robot from a picture at any pose."""

    def __init__(self, robot, spacing=0.006):
        m, rng = robot._arm.m, np.random.default_rng(0)
        self.robot, self.d, self.geoms = robot, mujoco.MjData(m), []
        root = m.body(C.ROOT).id
        for g in range(m.ngeom):
            if m.body_rootid[m.geom_bodyid[g]] != root or m.geom_type[g] != mujoco.mjtGeom.mjGEOM_MESH or \
                    m.geom_group[g] != 2:
                continue
            k = m.geom_dataid[g]
            V = m.mesh_vert[m.mesh_vertadr[k]:m.mesh_vertadr[k] + m.mesh_vertnum[k]]
            F = m.mesh_face[m.mesh_faceadr[k]:m.mesh_faceadr[k] + m.mesh_facenum[k]]
            a, u, v = V[F[:, 0]], V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]
            area = np.linalg.norm(np.cross(u, v), axis=1) / 2
            n = max(20, int(area.sum() / spacing ** 2))
            i, (s, t) = rng.choice(len(F), n, p=area / area.sum()), rng.random((2, n))
            over = s + t > 1
            s[over], t[over] = 1 - s[over], 1 - t[over]
            self.geoms.append((g, a[i] + s[:, None] * u[i] + t[:, None] * v[i]))

    def drop(self, P, q, near=SKIN):
        if not len(P):
            return P, 0
        self.robot._pose_model(self.d, q)
        S = np.vstack([self.d.geom_xpos[g] + X @ self.d.geom_xmat[g].reshape(3, 3).T for g, X in self.geoms])
        far = cKDTree(S).query(P, distance_upper_bound=near)[0] > near
        return P[far], int((~far).sum())


class SelfCal:
    """The camera's calibration error, from the robot's own body in the picture (PLAN amendment 14): its surface is known from the encoders and
    the meshes, the table is the plane z = 0 it stands on. Small rotation w and shift t that bring the seen points onto both, robustly."""

    def __init__(self, robot, spacing=0.004):
        m, rng = robot._arm.m, np.random.default_rng(1)
        self.robot, self.d, self.geoms, self.x, self.info = robot, mujoco.MjData(m), [], np.zeros(6), {}
        root = m.body(C.ROOT).id
        for g in range(m.ngeom):
            if m.body_rootid[m.geom_bodyid[g]] != root or m.geom_type[g] != mujoco.mjtGeom.mjGEOM_MESH or m.geom_group[g] != 2:
                continue
            k = m.geom_dataid[g]
            V = m.mesh_vert[m.mesh_vertadr[k]:m.mesh_vertadr[k] + m.mesh_vertnum[k]]
            F = m.mesh_face[m.mesh_faceadr[k]:m.mesh_faceadr[k] + m.mesh_facenum[k]]
            a, u, v = V[F[:, 0]], V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]
            N = np.cross(u, v)
            area = np.linalg.norm(N, axis=1) / 2
            if not area.sum():
                continue
            i, (s, t) = rng.choice(len(F), max(20, int(area.sum() / spacing ** 2)), p=area / area.sum()), rng.random((2, max(20, int(area.sum() / spacing ** 2))))
            over = s + t > 1
            s[over], t[over] = 1 - s[over], 1 - t[over]
            self.geoms.append((g, a[i] + s[:, None] * u[i] + t[:, None] * v[i], N[i] / np.maximum(2 * area[i], 1e-12)[:, None]))

    PIVOT = np.array([0.15, 0.0, 0.0])

    def apply(self, P):
        w, t = self.x[:3], self.x[3:]
        q = P - self.PIVOT
        return P + np.cross(w, q) + t

    def fit(self, P, q):
        """P: every seen point (nominal camera pose, z not yet levelled); q: the measured joint vector."""
        self.robot._pose_model(self.d, q)
        S = np.vstack([self.d.geom_xpos[g] + X @ self.d.geom_xmat[g].reshape(3, 3).T for g, X, _ in self.geoms])
        N = np.vstack([n @ self.d.geom_xmat[g].reshape(3, 3).T for g, _, n in self.geoms])
        front = ((np.asarray(CAM_NOMINAL['pos']) - S) * N).sum(1) > 0       # surfaces turned to the camera
        S, N = S[front], N[front]
        tree = cKDTree(S)
        lo, hi = S.min(0) - 0.03, S.max(0) + 0.03
        B = P[((P > lo) & (P < hi)).all(1)]
        B = B[(B[:, 2] > 0.012)]
        T_ = P[(np.abs(P[:, 2]) < 0.01) & (P[:, 0] > 0.0) & (P[:, 0] < 0.4) & (np.abs(P[:, 1]) < 0.3)][::40]
        if len(B) < SELF_MIN:
            self.info = dict(robot_points=len(B))
            return False
        x = np.zeros(6)
        W0 = np.diag(1 / np.r_[np.full(3, np.radians(SELF_ROT)), np.full(3, SELF_SHIFT)] ** 2)
        for near in (0.02, 0.012, 0.008, 0.006, 0.006, 0.006, 0.006, 0.006):
            self.x = x
            b, tt = self.apply(B), self.apply(T_)
            dist, i = tree.query(b, distance_upper_bound=near)
            ok = np.isfinite(dist)
            if ok.sum() < SELF_MIN:
                self.x = np.zeros(6)
                return False
            n, e = N[i[ok]], ((b[ok] - S[i[ok]]) * N[i[ok]]).sum(1)
            J = np.c_[np.cross(B[ok] - self.PIVOT, n), n]                 # d e / d (w, t)
            k = 1 / (1 + (e / SELF_NOISE) ** 2) / SELF_NOISE ** 2 / SELF_SHARE
            z = np.zeros((len(tt), 3)); z[:, 2] = 1
            Jt, et = np.c_[np.cross(T_ - self.PIVOT, z), z], tt[:, 2]
            kt = 1 / (1 + (et / SELF_NOISE) ** 2) / SELF_NOISE ** 2 / SELF_SHARE
            A = J.T @ (J * k[:, None]) + Jt.T @ (Jt * kt[:, None]) + W0
            x = x - np.linalg.solve(A, J.T @ (k * e) + Jt.T @ (kt * et) + W0 @ x)
        self.x = x
        self.info = dict(robot_points=int(ok.sum()), turn_deg=np.round(np.degrees(x[:3]), 2).tolist(), shift_mm=np.round(1000 * x[3:], 1).tolist(), left_mm=round(1000 * float(np.median(np.abs(e))), 2))
        return True


class SmoothTwoFinger(TwoFinger):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._P = np.empty((0, C.N + 1))                           # commands still to be sent: arm joints, jaw
        self._going_home = self._holding = self._down = self._up = self._opened = self._step_off = False
        self._skin = self._see_home = self._cal = None
        self.stats = dict(blends=0, overlap_s=0.0, looks_moving=0, looks_home=0, jumps=0, stretched=0, rechecks=0)

    # ---------------------------------------------------------------- a spare joint: other postures for the same hand pose
    def grip_limit(self, newton=None):
        """The most each finger presses with from now on (N); None: the robot's usual. Returns the limit set."""
        lo, hi = C.GRIP_RANGE
        n = C.GRIP_N if newton is None else float(np.clip(newton, lo, hi))
        self.flush()
        self._arm.m.actuator_forcerange[self._arm.act] = [-n * C.ACT_PER_N, n * C.ACT_PER_N]
        self.log('grip_limit', newton=n)
        return n

    def _touch_is_real(self, p, n, R, a, tool, newton):
        """A suspected touch at p, moving along n: back and forth over the spot. What stands there is felt in front and not behind; a wrong feeling does not follow the hand."""
        arm, D = self._arm, []
        A = {s: self._ik(p + s * n, R, a, tool, drift=0.0)[0] for s in (-CHECK_BACK, CHECK_IN)}

        def at(s):
            b, k, g = arm.a_des.copy(), CHECK_MOVE, []
            for j in range(1, k + 1):
                arm.tick(b + min_jerk(j / k) * (A[s] - b), arm.jaw_des)
                g.append(arm.force())
                if s > 0 and j > 2 and np.linalg.norm(g[-1] - g[-3]) > KNOCK * newton:
                    return None                                 # a knock on the way in
            f = []
            for _ in range(CHECK_WAIT + CHECK_MEAN):
                arm.tick(A[s], arm.jaw_des)
                f.append(arm.force())
            return np.mean(f[CHECK_WAIT:], axis=0)
        real, out = True, at(-CHECK_BACK)
        for c in range(CHECK_MOST):
            in_ = at(CHECK_IN)
            if in_ is None:
                at(-CHECK_BACK)
                f = KNOCK * newton
                break
            back = at(-CHECK_BACK)
            D.append(in_ - (out + back) / 2)                    # against before and after: a steady drift falls out
            out = back
            f = float(np.linalg.norm(np.mean(D, axis=0)))
            if f > newton * CHECK_REAL:
                break
            if f < newton * CHECK_FREE:
                real = False
                break
        else:
            real = f > newton
        self.log('touch_check', real=real, newton=round(f, 1), rounds=c + 1)
        return real

    def push_until(self, p, R, newton=4.0, speed=0.025, anywhere=False):
        """Slowly in a straight line towards p, stopping where the wrist feels `newton` against the motion (anywhere: in any direction). Returns (stopped, m moved)."""
        self.flush()
        self.hold(0.4)
        self.flush()
        arm, tool, p0 = self._arm, self._tool(self._arm.jaw_des), self.tcp()
        way = np.asarray(p, float) - p0
        L = float(np.linalg.norm(way))
        if L < 1e-4:
            return False, 0.0
        n, a, F0, F, x = way / L, arm.a_des.copy(), arm.force(), np.zeros(3), 0.0
        self._budget(L / speed + 0.3)
        i, w, past, old, false, lim, raw = 0, 0.6 if anywhere else 0.3, [a.copy()], [], 0, newton, [F0] * 3
        if anywhere:
            lim = float(np.clip(arm.doubt(), newton, LIM_MOST * newton))
        arm.careful = anywhere
        if anywhere and os.environ.get('LIMIT_OFF'):              # comparison only (PLAN amendment 13)
            newton = lim = 1e9
        lag = LAG if anywhere else 30
        while x < L:
            i += 1
            x = min(L, x + speed * arm.ctrl_dt * min(1.0, i / 20))
            a, _, _ = self._ik(p0 + x * n, R, a, tool, drift=0.0)
            arm.tick(a, arm.jaw_des)
            past = (past + [a.copy()])[-9:]
            raw = raw[1:] + [arm.force()]
            F = (1 - w) * F + w * (raw[-1] - F0)
            knock = anywhere and i > 2 and np.linalg.norm(raw[2] - raw[0]) > KNOCK * newton      # nothing it feels wrongly jumps like that
            # a touch comes at once, what the arm feels wrongly comes slowly: the change against a moment ago counts, or much more in all
            old.append(F.copy())
            dF = F - (np.mean(old[-lag - 6:-lag + 6], axis=0) if not anywhere and len(old) >= 30 else np.mean(old[-lag - 3:-lag + 2], axis=0) if anywhere and len(old) >= lag + 3
                      else np.mean(old[:6], axis=0) if len(old) > 6 else F)
            size = lambda f: np.linalg.norm(f) if anywhere else -f @ n
            if knock or size(dF) > lim or size(F) > FELT_ALL * newton:
                if anywhere and not knock and not self._touch_is_real(p0 + x * n, n, R, a, tool, newton):
                    false += 1                                 # nothing there: on from here, feeling afresh
                    lim = float(np.clip(FALSE_UP * size(dF), lim, LIM_MOST * newton))      # it feels this much here with nothing there
                    F0, F, i, old, past = arm.force(), np.zeros(3), 0, [], [arm.a_des.copy()]
                    raw = [F0] * 3
                    a = arm.a_des.copy()
                    continue
                for b in past[::-1] if anywhere else ():      # at once back to where it was free
                    arm.tick(b, arm.jaw_des)
                break
        arm.careful = False
        self.log('push_until', stopped=bool(x < L), false_touches=false, knock=bool(anywhere and knock), limit=round(lim, 1), moved_mm=round(x * 1000, 1), newton=round(float(np.linalg.norm(F) if anywhere else -F @ n), 1))
        return x < L, x

    def room(self, q):
        """Rad from the nearest joint end at the joint vector q."""
        a = self._arm_of(q)
        return float(np.minimum(a - self._arm.lo, self._arm.hi - a).min())

    def postures(self, q=None, step=0.12, most=25):
        """Joint vectors that keep the hand exactly where it is and move only the elbow, nearest first (none for 6 joints).
        q: from there instead of here. [(joint vector, way there)]: the way is a list of arm joints from here, for `take_posture`."""
        if C.N <= 6:
            return []
        e = self._end() if q is None else np.r_[self._arm_of(q), q[5]]
        arm, tool, out = self._arm, self._tool(e[C.N]), []
        p, R = self._fk(e[:C.N], tool)
        jp, jr = np.zeros((3, arm.mk.nv)), np.zeros((3, arm.mk.nv))
        for sign in (1, -1):
            a, way, last = e[:C.N].copy(), [e[:C.N].copy()], None
            for _ in range(most):
                arm.flange(a)
                mujoco.mj_comPos(arm.mk, arm.dk)
                mujoco.mj_jacSite(arm.mk, arm.dk, jp, jr, arm.sid)
                n = np.linalg.svd(np.r_[jp, 0.25 * jr][:, :C.N])[2][-1]
                n = n * (sign if last is None else np.sign(n @ last) or 1.0)
                if last is None and n[np.argmax(np.abs(n))] * sign < 0:
                    n = -n
                b, ep, er = self._ik(p, R, a + step * n, tool, drift=0.0)
                if ep > 0.0005 or er > 0.005 or np.abs(b - a).max() > 3 * step or (b < arm.lo + 0.02).any() or (b > arm.hi - 0.02).any():
                    break
                last, a = n, b
                way.append(b.copy())
                out.append((len(way), self._pack(b, e[C.N]), np.array(way)))
        return [(q, w) for _, q, w in sorted(out, key=lambda x: x[0])]

    def take_posture(self, way):
        """Move the elbow along `way` (from postures) while the hand stays still."""
        e, W = self._end(), np.asarray(way)
        tool = self._tool(e[C.N])
        p, R = self._fk(e[:C.N], tool)
        n = self._n(max(0.6, 1.875 * (np.abs(np.diff(W, axis=0)) / (0.5 * C.DQ_MAX)).max(1).sum()))
        self._budget(n * self._arm.ctrl_dt)
        x, S = np.arange(len(W)), []
        for i in range(1, n + 1):
            u = min_jerk(i / n) * (len(W) - 1)
            a = np.array([np.interp(u, x, W[:, k]) for k in range(C.N)])
            S.append(np.r_[self._ik(p, R, a, tool, drift=0.0)[0], e[C.N]])
        self._add(np.array(S))

    def plan_turn(self, P, Rs, q0, free):
        """A joint path for the hand poses (P[i], Rs[i]) that ends with the hand and wrist at least `free` above the table, for an arm whose elbow decides that.
        Planned backwards: good arm positions for the last pose first, then each traced back to the first pose without the pull to the usual posture
        (with it, every elbow falls back into the same path). Returns (way, Q, height at the end): `way` moves only the elbow, for take_posture; Q for
        play_turn. None if there is none."""
        if C.N <= 6:
            return None
        tool, a0, arm = self._tool(q0[5]), self._arm_of(q0), self._arm
        low = lambda a: float(self.hand_points(self._pack(a, q0[5]))[:, 2].min())
        rng, ends = np.random.default_rng(0), []
        starts = [a0, self._arm_of(self.seed(P[-1]))] + list(rng.uniform(arm.lo, arm.hi, (TURN_STARTS, C.N)))
        for b in starts:
            a, ep, er = self._ik(P[-1], Rs[-1], b, tool, 150)
            if ep > 0.002 or er > 0.02 or any(np.abs(a - e[2]).max() < 0.05 for e in ends):
                continue
            h = low(a)
            if h >= free and arm.self_room(a) >= SELF_OK * arm.free and np.minimum(a - arm.lo, arm.hi - a).min() > 0.05:
                ends.append((float(np.abs(a - a0).max()), h, a))
        for _, h, a in sorted(ends, key=lambda e: e[0]):                 # the least change of the arm first
            Q, ok = [a], True
            for p, R in zip(P[-2::-1], Rs[-2::-1]):
                b, ep, er = self._ik(p, R, Q[-1], tool, drift=0.0)
                if ep > 0.002 or er > 0.02 or np.abs(b - Q[-1]).max() > TURN_STEP or np.minimum(b - arm.lo, arm.hi - b).min() < 0.02:
                    ok = False
                    break
                Q.append(b)
            if not ok:
                continue
            Q = np.array(Q[::-1])
            if min(low(b) for b in Q[::6]) < 0.01:
                continue
            way = [a0]                                                   # only the elbow moves, from here to where the path begins
            for u in np.linspace(0, 1, 41)[1:]:
                b, ep, er = self._ik(P[0], Rs[0], (1 - u) * a0 + u * Q[0], tool, drift=0.0)
                if ep > 0.002 or er > 0.02 or np.abs(b - way[-1]).max() > TURN_STEP:
                    ok = False
                    break
                way.append(b)
            if ok and np.abs(way[-1] - Q[0]).max() < 0.05:
                return np.array(way), Q, h
        return None

    def play_turn(self, t, Q):
        """Drive the arm joints Q at times t (s from now), at rest at both ends; slower where a joint would be too fast."""
        t, k = np.unique(np.asarray(t, float), return_index=True)
        Q, e = np.asarray(Q)[k], self._end()
        n = self._n(t[-1])
        self._budget(n * self._arm.ctrl_dt)
        A = CubicSpline(t, Q)(np.linspace(0, t[-1], n + 1)[1:])
        A = A + (e[:C.N] - Q[0]) * (1 - min_jerk(np.linspace(0, 1, n + 1)[1:]))[:, None]
        self._add(np.c_[A, np.full(n, e[C.N])])

    def reach(self, p, R, q0, loose=False):
        """As the contract; if the search from q0 gets stuck at a joint's end, it also starts with the elbow elsewhere."""
        ok, q = super().reach(p, R, q0, loose=loose)
        if C.N <= 6:
            return ok, q
        apart = lambda a: self._arm.self_room(a) >= SELF_OK * self._arm.free
        ok = ok and apart(self._arm_of(q))
        room = lambda a: float(np.minimum(a - self._arm.lo, self._arm.hi - a).min())
        free = not self._holding                         # an empty hand may take another way round; a held part should not
        if ok and (not free or room(self._arm_of(q)) > ROOM):
            return ok, q
        tool, a0 = self._tool(q0[5]), self._arm_of(q0)
        base = self._arm_of(self.seed(p))
        best = (ROOM * 10 - room(self._arm_of(q)), self._arm_of(q)) if ok else None
        for s in (0.0, 0.7, -0.7, 1.4, -1.4):
            for start in ((a0, base) if s else (base,)):
                b = start.copy()
                b[2] += s
                b[0] -= 0.8 * s
                b, ep, er = self._ik(p, R, np.clip(b, self._arm.lo, self._arm.hi), tool, 120, 0.08 if loose else 0.25)
                if ep < 0.003 and er < (0.35 if loose else 0.05) and apart(b):
                    cost = 0.1 * np.abs(b - a0).max() + (0 if room(b) > ROOM else 10 * ROOM - room(b))
                    if best is None or cost < best[0]:
                        best = cost, b
        return (False, q) if best is None else (True, self._pack(best[1], q0[5]))

    # ---------------------------------------------------------------- the queue
    def _end(self):
        return self._P[-1].copy() if len(self._P) else np.r_[self._arm.a_des, self._arm.jaw_des]

    def _run(self, n=None):
        n = len(self._P) if n is None else max(0, min(n, len(self._P)))
        for c in self._P[:n]:
            if self.time_limit is not None and self._arm.t > self.time_limit:
                raise TimeoutError(f'simulated time limit {self.time_limit} s reached (t={self._arm.t:.1f} s)')
            self._arm.tick(c[:C.N].copy(), float(c[C.N]))
        self._P = self._P[n:]

    def flush(self):
        self._run()
        self._going_home = self._down = False

    def _pinch(self, c):
        """The point between the pads and the hand's orientation (whatever is held) for a command."""
        return self._fk(c[:C.N], (0.0, 0.15))

    def _points(self, Q):
        return np.array([self._pinch(c)[0] for c in Q])

    def _dist(self, Q, ref):
        p0, R0 = self._pinch(ref)
        out = np.empty(len(Q))
        for i, c in enumerate(Q):
            p, R = self._pinch(c)
            out[i] = np.linalg.norm(p - p0) + 0.05 * np.linalg.norm(rot_err(R, R0))
        g = np.array([self._arm.gap_of(c[C.N]) for c in Q])
        return np.maximum(out, np.abs(g - self._arm.gap_of(ref[C.N])))

    def _limited(self, S):
        dt, prev, out = self._arm.ctrl_dt, self._end(), []
        k = (np.abs(np.diff(np.vstack([prev, S])[:, :C.N], axis=0)) / C.DQ_PATH).max() / dt
        if C.DDQ_MAX is not None and len(S) > 2:
            S, k = self._slowed(prev, S), 0.0
        if 1 < k <= STRETCH_MAX:                             # a path a little too fast: all of it slower, evenly
            x, y = np.arange(len(S) + 1), np.vstack([prev, S])
            S = np.array([np.interp(np.linspace(0, len(S), int(np.ceil(k * len(S))) + 1)[1:], x, y[:, j])
                          for j in range(C.N + 1)]).T
            self.stats['stretched'] += 1
        for c in S:
            d = (np.abs(c[:C.N] - prev[:C.N]) / C.DQ_MAX).max()
            if d > dt:
                n = int(np.ceil(1.875 * d / dt))
                out += [prev + min_jerk(i / n) * (c - prev) for i in range(1, n)]
                self.stats['jumps'] += 1
            out.append(c)
            prev = c
        return np.array(out)

    def _slowed(self, prev, S):
        """The same path, slower only around the moments that ask for more speed or acceleration than the arm has."""
        dt, X = self._arm.ctrl_dt, np.vstack([prev, S])
        for _ in range(6):
            v = np.abs(np.diff(X[:, :C.N], axis=0) / dt / C.DQ_PATH).max(1)
            acc = np.abs(np.diff(np.vstack([X[:1], X, X[-1:]])[:, :C.N], 2, axis=0)) / C.DDQ_MAX / dt ** 2
            need = np.maximum(np.maximum(np.r_[v, 0], np.r_[0, v]), np.sqrt(acc.max(1) / DDQ_SHARE))
            if need.max() <= 1.02 or len(X) > 4000:
                break
            need = np.clip(need, 1.0, STRETCH_MAX)
            W = 12                                             # ticks on each side: slow down before, speed up after
            near = np.array([need[max(0, i - W):i + W + 1].max() for i in range(len(need))])
            h = np.hanning(2 * W + 3)[1:-1]
            rate = np.convolve(np.pad(near, W, mode='edge'), h / h.sum(), 'valid')       # seconds per second of the plan
            t = np.r_[0, np.cumsum((rate[1:] + rate[:-1]) / 2)]
            X = CubicSpline(t, X, bc_type='clamped')(np.linspace(0, t[-1], int(np.ceil(t[-1])) + 1))
            self.stats['stretched'] += 1
        return X[1:]

    def _add(self, S):
        e = self._end()
        if np.abs(S - e).max() < 1e-5:                       # nothing moves (e.g. a step off that the finger took)
            return
        S = self._limited(S)
        a, b = self._pinch(e)[0], self._pinch(S[-1])[0]
        side = np.linalg.norm(b[:2] - a[:2])
        down = b[2] < a[2] - DOWN and side < 0.5 * (a[2] - b[2])
        up = b[2] > a[2] + DOWN and side < 0.5 * (b[2] - a[2])
        if self._down and not down:
            self.flush()                                     # leave a place only after having been there
        if self._step_off:
            self.flush()
            self._settle(0.2)
        step_off = self._opened and not up and np.linalg.norm(b - a) < 0.03
        self._opened = False
        if len(self._P):
            end = self._end()
            M = min(len(self._P), len(S))
            r = BLEND_NEAR if down or up or self._up else BLEND_HELD if self._holding else BLEND_FREE
            m = self._turn(S, end, M) if self._going_home and not down else self._corner(S, end, M, r)
            while m > 0:                                     # two overlapping moves add up: not past the joint limit
                X = np.vstack([self._P[-m - 1:], np.tile(end, (len(S) - m, 1))])
                X[-len(S):] += S - end
                if (np.abs(np.diff(X[:, :C.N], axis=0)) / C.DQ_SUM).max() <= self._arm.ctrl_dt:
                    break
                m = int(0.75 * m)
            self._run(len(self._P) - m)
            S = np.vstack([self._P, np.tile(end, (len(S) - m, 1))]) + (S - end)
            self.stats['blends'] += int(m > 0)
            self.stats['overlap_s'] = round(self.stats['overlap_s'] + m * self._arm.ctrl_dt, 2)
        self._P, self._going_home, self._down, self._up, self._step_off = S, False, down, up, step_off

    def _corner(self, S, end, M, r):
        """The longest overlap whose path stays within r of the two moves done one after the other."""
        A, B = self._P[-M:], S[:M]
        pa, pb, c = self._points(A), self._points(B), self._pinch(end)[0]
        way = cKDTree(np.vstack([pa, pb]))
        ta = self._dist(A, end) - np.linalg.norm(pa - c, axis=1)
        tb = self._dist(B, end) - np.linalg.norm(pb - c, axis=1)
        for m in range(M, 0, -max(1, M // 25)):
            x = pa[M - m:] + pb[:m] - c
            if (way.query(x)[0] + np.maximum(0, np.minimum(ta[M - m:], tb[:m]))).max() <= r:
                return m
        return 0

    def _turn(self, S, end, M):
        """Out of a swing home: the longest overlap for which the hand stays above the lower of its two ends."""
        z_to = self._pinch(S[-1])[0][2]
        for m in range(M, 0, -max(1, M // 8)):
            rest = np.vstack([self._P[-m:], np.tile(end, (len(S) - m, 1))]) + (S - end)
            z = self._points(rest[::4])[:, 2]
            if z.min() >= min(z[0], z_to) - 0.005:
                return m
        return 0

    # ---------------------------------------------------------------- state
    @property
    def t(self):
        return self._arm.t + len(self._P) * self._arm.ctrl_dt

    @property
    def q(self):
        e = self._end()
        return self._pack(e[:C.N], e[C.N])

    def tcp(self):
        e = self._end()
        return self._fk(e[:C.N], self._tool(e[C.N]))[0]

    def _now_R(self):
        return self._fk(self._end()[:C.N], (0.0, 0.0))[1]

    def _near_end(self):
        n = min(len(self._P), 80)
        if n:
            left = self._dist(self._P[-n:], self._end())
            k = int(np.argmax(left <= (BLEND_HELD if self._holding else BLEND_FREE)))
            self._run(len(self._P) - max(READ, n - k))

    def _ready(self):
        if self._down:
            self.flush()
        elif not self._going_home:
            self._near_end()

    def tcp_measured(self):
        if not self._going_home:
            self.flush()
        return super().tcp_measured()

    def _track(self):
        tool = self._tool(self._arm.jaw_des)
        return float(np.linalg.norm(self._fk(self._d.qpos[:C.N].copy(), tool)[0] - self._fk(self._arm.a_des, tool)[0]))

    def tracking_error(self):
        self._ready()
        return self._track()

    def gap(self):
        self._ready()
        return super().gap()

    # ---------------------------------------------------------------- motion
    def _n(self, T):
        return max(1, int(round(T / self._arm.ctrl_dt)))

    def _dip(self, S):
        """(m the hand goes below the lower of its two ends on the way S, its lowest point)."""
        z = [float(self.hand_points(self._pack(c[:C.N], c[C.N]))[:, 2].min()) for c in S]
        return min(z[0], z[-1]) - min(z), min(z)

    def _sweep(self, S):
        """The farthest (m) a point of the hand below C.DIP_LOW gets, sideways, from both its places at the two ends of the way S: it may knock what stands there."""
        P = np.array([self.hand_points(self._pack(c[:C.N], c[C.N])) for c in S])
        far = np.minimum(np.linalg.norm(P[:, :, :2] - P[0, :, :2], axis=2), np.linalg.norm(P[:, :, :2] - P[-1, :, :2], axis=2))
        return float(np.where(P[:, :, 2] < C.DIP_LOW, far, 0.0).max())

    def _over(self, e, c1):
        """Ways from e to c1 in three pieces, a stop between them: straight up until the hand is clear of C.DIP_LOW, across, straight down. Across also by an arm less folded."""
        ends = []
        for c in (e, c1):
            p, R = self._fk(c[:C.N], self._tool(c[C.N])); rows, a = [], c[:C.N]
            for up in np.arange(0.0, 0.201, 0.01):
                if up:
                    a, ep, er = self._ik(p + [0, 0, up], R, a, self._tool(c[C.N]), drift=0.0)
                    if ep > 0.004 or er > 0.1: break
                rows.append(np.r_[a, c[C.N]])
                if self.hand_points(self._pack(a, c[C.N]))[:, 2].min() > C.DIP_LOW + 0.02: break
            ends.append(np.array(rows))
        A, B = ends[0], ends[1][::-1]
        n = lambda d: self._n(max(T_MIN, 1.875 * (np.abs(d) / C.DQ_FREE).max()))
        ease = lambda k: np.array([min_jerk(i / k) for i in range(1, k + 1)])

        def along(X):                                                   # through the rows X, evenly, starting and ending at rest
            if len(X) < 2: return np.empty((0, C.N + 1))
            return CubicSpline(np.linspace(0, 1, len(X)), X)(ease(n(np.abs(np.diff(X, axis=0)).sum(0))))
        X = self._across(A[-1], B[0])
        if X is None:
            return []
        m = CubicSpline(np.linspace(0, 1, len(X)), X)(ease(n(np.abs(np.diff(X, axis=0)).sum(0)))) if len(X) > 2 else A[-1] + ease(n(B[0] - A[-1]))[:, None] * (B[0] - A[-1])
        return [(None, np.vstack([along(A), m, along(B)]), 'over' if len(X) == 2 else 'over, searched')]

    def _across(self, a, b, tries=600, step=0.35):
        """Joint places from a to b with the hand always above C.DIP_LOW and the own links apart: straight, else a search from both ends (RRT-Connect, Kuffner and LaValle 2000), shortened.
        Always the same for the same ends."""
        N, rng = C.N, np.random.default_rng(0)
        x0, x1 = a[:N], b[:N]
        free = lambda x: self.hand_points(self._pack(x, max(a[N], b[N])))[:, 2].min() > C.DIP_LOW + 0.005 and (not self._arm.free or self._arm.self_room(x) > 0.8 * self._arm.free)
        def clear(x, y):
            k = max(2, int(np.ceil(np.abs(y - x).max() / 0.06)) + 1)
            order = sorted(range(1, k), key=lambda i: -min(i, k - i))   # the middle first: it fails soonest
            return all(free(x + i / k * (y - x)) for i in order)
        if not (free(x0) and free(x1)):
            return None
        if clear(x0, x1):
            return np.array([a, b])
        if self._holding:                                               # a searched way may turn the hand over
            return None
        lo, hi = np.maximum(np.minimum(x0, x1) - 1.0, self._arm.lo[:N] + 0.05), np.minimum(np.maximum(x0, x1) + 1.0, self._arm.hi[:N] - 0.05)
        T, up, path = [[x0], [x1]], [[-1], [-1]], None
        def grow(t, x, far):
            while True:
                D = np.array(T[t]); i = int(np.linalg.norm(D - x, axis=1).argmin()); d = x - D[i]; r = np.linalg.norm(d)
                y = x if r <= step else D[i] + d * step / r
                if r < 1e-9 or not clear(D[i], y) or not free(y): return r < 1e-9
                T[t].append(y); up[t].append(i)
                if r <= step: return True
                if not far: return False
        for i in range(tries):
            t = i % 2
            n0 = len(T[t]); grow(t, rng.uniform(lo, hi), False)
            if len(T[t]) > n0 and grow(1 - t, T[t][-1], True):
                back = lambda t_, j: [T[t_][j]] + (back(t_, up[t_][j]) if up[t_][j] >= 0 else [])
                q = T[t][-1]; j = [int(np.linalg.norm(np.array(T[u_]) - q, axis=1).argmin()) for u_ in (0, 1)]
                path = back(0, j[0])[::-1] + back(1, j[1])[1:]
                break
        if path is None:
            return None
        P = np.array(path)
        def fine(P):
            return np.vstack([P[:1]] + [P[i] + np.linspace(0, 1, max(2, int(np.ceil(np.abs(P[i + 1] - P[i]).max() / 0.08))) + 1)[1:, None] * (P[i + 1] - P[i]) for i in range(len(P) - 1)])
        P = fine(P)
        for _ in range(60):                                             # shorten
            i, j = sorted(rng.integers(0, len(P), 2))
            if j - i > 2 and clear(P[i], P[j]):
                P = np.vstack([P[:i], fine(P[[i, j]]), P[j + 1:]])
        for _ in range(8):                                              # round the corners, as far as the way stays clear
            Q = P.copy(); Q[1:-1] = 0.25 * P[:-2] + 0.5 * P[1:-1] + 0.25 * P[2:]
            if not all(free(x) for x in Q): break
            P = Q
        s_ = np.linspace(0, 1, len(P))[:, None]
        return np.hstack([P, a[N] + s_ * (b[N] - a[N])])

    def _round(self, e, c1, T):
        """A move straight in the joints from e to c1 is blind. Would the arm press on its own links, or the hand swing down low on the way: a way round, by the hand
        straight up first or by an arm less folded. None: straight is fine (or nothing better was found, which is logged)."""
        deep, over = getattr(C, 'DIP_LOW', None), getattr(C, 'DIP_LOW', None) and getattr(C, 'OVER', None)
        line = lambda k: e + np.linspace(0, 1, k)[:, None] * (c1 - e)
        dip = self._dip(line(25)) if deep and np.abs(c1 - e)[:C.N].max() > 0.05 else (0.0, 1.0)
        links = self._arm.may_go(e[:C.N], c1[:C.N])
        if links and (dip[0] <= DIP or dip[1] >= deep):
            return None
        p, R, tool, vias = *self._fk(e[:C.N], self._tool(e[C.N])), self._tool(e[C.N]), []
        ups = {}
        for up in (0.04, 0.08, 0.12, 0.16):
            a, ep, er = self._ik(p + [0, 0, up], R, e[:C.N], tool, drift=0.0)
            if ep < 0.004 and er < 0.1:
                vias += [([share], [np.r_[a, e[C.N]]], f'up {up}') for share in (0.3, 0.45)]
                ups[up] = np.r_[a, e[C.N]]
        p1, R1 = self._fk(c1[:C.N], self._tool(c1[C.N]))
        for up, v in ups.items():                                       # up, across, down
            a, ep, er = self._ik(p1 + [0, 0, up], R1, c1[:C.N], self._tool(c1[C.N]), drift=0.0)
            if ep < 0.004 and er < 0.1:
                vias.append(([0.25, 0.75], [v, np.r_[a, c1[C.N]]], f'up {up} and down'))
        for open_ in (0.2, 0.4, 0.6, 0.8, 1.0):
            for share in (0.5, 0.25, 0.75):
                v = e + share * (c1 - e)
                v[1:C.N] += open_ * (C.A_SEED[1:] - v[1:C.N])
                vias.append(([share], [v], f'open {open_}'))
        if over:
            vias = self._over(e, c1) + vias
        u, best, wide = np.array([min_jerk(x) for x in np.linspace(0, 1, self._n(1.4 * T) + 1)[1:]]), None, 9.0
        for share, v, how in vias:
            way = np.clip(v if share is None else CubicSpline([0, *share, 1], np.array([e, *v, c1]), bc_type='clamped')(u), np.r_[self._arm.lo, -np.inf], np.r_[self._arm.hi, np.inf])
            if any(self._arm.self_room(w) < SELF_STOP * self._arm.free for w in way[::3]):
                continue
            d = self._dip(np.vstack([e, way[::max(1, len(way) // 25)], c1])) if deep else (0.0, 1.0)
            if best is None or d[0] < best[0] - 0.002:
                best = d[0], way, how, d[1]
            if d[0] <= DIP or d[1] >= (deep or 0.0):
                if not over:
                    best = d[0], way, how, d[1]
                    break
                w = self._sweep(np.vstack([e, way[::max(1, len(way) // 40)], c1]))       # not low: then the one that goes least sideways while low
                if w < wide - 0.002:
                    wide, good = w, (d[0], way, how, d[1])
                if w <= over:
                    break
        if wide < 9.0:
            best = good
        if best is None or (links and best[0] > dip[0] - 0.005):
            self.log('no_way_round', links_free=bool(links), dip_mm=round(1000 * dip[0]), lowest_mm=round(1000 * dip[1]))
            return None
        self.log('joints_round', by=best[2], links_free=bool(links), dip_mm=[round(1000 * dip[0]), round(1000 * best[0])], lowest_mm=[round(1000 * dip[1]), round(1000 * best[3])], sweep_mm=round(1000 * wide) if wide < 9 else None)
        return best[1]

    def move_joints(self, q, T, jaw=None):
        self._budget(T)
        e = self._end()
        a1 = self._arm_of(q)
        if len(np.asarray(q)) <= 6:
            a1[C.REST] = e[C.REST]
        c1 = np.r_[a1, e[C.N] if jaw is None else jaw]
        if not self._holding:
            T = min(T, max(T_MIN, 1.875 * (np.abs(c1 - e) / C.DQ_FREE).max()))
        T = max(T, 1.875 * (np.abs(c1[:C.N] - e[:C.N]) / C.DQ_PATH).max())       # the skills' times ignore the distance
        way = self._round(e, c1, T)
        if way is not None:
            return self._add(way)
        s = np.array([min_jerk(i / self._n(T)) for i in range(1, self._n(T) + 1)])[:, None]
        self._add(e + s * (c1 - e))

    def play_tool(self, p_fn, R_fn, T, jaw_fn=None, w_rot=0.25, tool_fn=None):
        """As ur5e.py, but queued. A path that works the jaw runs at once, from an empty queue (contact)."""
        if jaw_fn is not None:
            self.flush()
            return super().play_tool(p_fn, R_fn, T, jaw_fn, w_rot, tool_fn)
        self._budget(T)
        e, n, worst, S, held_back = self._end(), self._n(T), 0.0, [], 0
        a, tool = e[:C.N], self._tool(e[C.N])
        for i in range(1, n + 1):
            s = T * i / n
            b, ep, held = self._next(p_fn(s), R_fn(s), a, tool if tool_fn is None else tool_fn(s), w_rot, DRIFT * self._arm.ctrl_dt * np.sin(np.pi * i / n) ** 2)
            held_back += held
            if not held:
                far = float(np.abs(b - a).max())
                if self._arm.free and far > SELF_JUMP:            # the arm folds over to another shape: straight there, step by step (a curve through such a jump swings out)
                    m_ = int(np.ceil(far / 0.02))
                    S += [np.r_[a + min_jerk(k_ / m_) * (b - a), e[C.N]] for k_ in range(1, m_)]
                a = b
            worst = max(worst, ep)
            S.append(np.r_[a, e[C.N]])
        if self._arm.free and worst > PATH_MISS and tool_fn is None and n > 4:       # not from this elbow: another one first, if the whole line works from there
            k = np.unique(np.linspace(0, n, min(n, 60) + 1).round().astype(int))
            p0, R0 = self._fk(e[:C.N], tool)
            got = self.plan_turn([p0] + [np.asarray(p_fn(T * i / n), float) for i in k[1:]], [R0] + [np.asarray(R_fn(T * i / n), float) for i in k[1:]], self._pack(e[:C.N], e[C.N]), 0.0)
            self.log('path_again', worst_mm=round(1000 * worst, 1), found=got is not None, elbow_rad=None if got is None else round(float(np.abs(got[0][-1] - got[0][0]).max()), 2))
            if got is not None:
                self.take_posture(got[0])
                self.play_turn(k * T / n, got[1])
                return 0.0
        if held_back:
            self.log('held_back', ticks=held_back, worst_mm=round(1000 * worst, 1))
        self._add(np.array(S))
        return worst

    def play_joints(self, t, Q, jaw=None):
        self.flush()
        super().play_joints(t, Q, jaw)

    def hold(self, T, jaw=None):
        self._budget(T)
        if self._holding and not self._down and T <= HOVER and jaw is None and len(self._P):
            return self._near_end()
        self.flush()
        if T > SETTLE_MAX or jaw is not None:
            return self._arm.hold(T, jaw)
        self._settle(T)

    def _enc(self):
        return np.r_[self._d.qpos[:C.N], self._arm.jaw_now()]

    def _settle(self, T):
        q0, still = self._enc(), 0
        for _ in range(int(round(T / self._arm.ctrl_dt))):
            self._arm.hold(self._arm.ctrl_dt)
            q1 = self._enc()
            still = still + 1 if np.abs(q1 - q0).max() / self._arm.ctrl_dt < C.STILL else 0
            q0 = q1
            if still >= STILL_TICKS:
                return

    def open(self, gap, T=0.3):
        self.flush()
        sink, was = float(getattr(C, 'SINK', 0.0)), self._arm.gap_of(self._arm.jaw_now())
        eases = bool(sink)
        tool = self._tool(self._arm.jaw_des)
        p, R = self._fk(self._arm.a_des, tool)
        sink = min(sink, p[2] - C.PAD_HALF_H - 0.003)                 # as far as there is room under the fingertips
        if self._holding and sink > 0.0005:
            self._let_go(min(gap, C.GAP_MAX), max(T, 0.3), sink, p, R, tool)
        else:
            super().open(gap, T)
        if eases:                                                     # the fingers press outwards on something: a little back, or it comes along
            now = self._arm.gap_of(self._arm.jaw_now())
            if min(gap, C.GAP_MAX) - now > 0.002 and now > was + 0.003:
                self.log('open_blocked', gap_mm=round(1000 * now, 1), wanted_mm=round(1000 * gap, 1))
                super().open(max(now - 0.003, was + 0.002), 0.1)
        self._holding, self._opened = False, True

    def _let_go(self, gap, T, sink, p, R, tool):
        """Open and sink a little meanwhile, then up again: what rested on a ledge of a fingertip must not go with it."""
        self._budget(T)
        arm = self._arm
        j0, j1 = arm.jaw_des, arm.jaw_of(gap)
        if self._h is not None:
            self._play = max(0.0, gap / 2 - self._h)
        n, a, a0 = max(1, int(round(T / arm.ctrl_dt))), arm.a_des.copy(), arm.a_des.copy()
        F0, F, low, stop = arm.force(), np.zeros(3), 0.0, False
        for i in range(1, n + 1):
            u = i / n
            F = 0.5 * F + 0.5 * (arm.force() - F0)
            stop = stop or np.linalg.norm(F) > max(SINK_N, 2.0 * arm.doubt())      # it stands already
            low = low if stop else min_jerk(min(1.0, u / 0.4))
            z = low * (1 - min_jerk(np.clip((u - 0.7) / 0.3, 0.0, 1.0)))
            a = a0 if i == n else self._ik(p - np.r_[0, 0, sink * z], R, a, tool, drift=0.0)[0]
            arm.tick(a, j0 + min_jerk(u) * (j1 - j0))

    def home(self, T=1.5, settle=0.4):
        self._holding = False
        self._rise()
        self.move_joints(self._pack(C.A_HOME, 0.0), T, jaw=self._arm.jaw_of(0.05))
        self._h, self._play, self._going_home = None, 0.0, True

    # ---------------------------------------------------------------- camera
    def _measured(self):
        return self._pack(self._d.qpos[:C.N].copy(), self._arm.jaw_now())

    def _picture(self, roi=None):
        """The kit's look with the camera's error taken out first, as found from the robot's own body (first picture; the camera stands still)."""
        if not getattr(C, 'SELF_CAL', False):
            return super().look(*(() if roi is None else (roi,)))
        rgb, depth = self._cam.render(self._d, rng=self.rng)
        P = self._cam.backproject(depth, CAM_NOMINAL['pos'], RCAL)
        if self._cal is None:
            self._cal = SelfCal(self)
            ok = self._cal.fit(P, self._measured())
            self.log('self_calibration', ok=ok, **self._cal.info)
        P = self._cal.apply(P)
        x0, x1, y0, y1 = VIEW if roi is None else roi
        P = P[(P[:, 0] > x0) & (P[:, 0] < x1) & (P[:, 1] > y0) & (P[:, 1] < y1)].copy()
        P[:, 2] = table_heights(P, self.rng)
        return rgb, P[(P[:, 2] > 0.006) & (P[:, 2] < 0.3)]

    def look(self, *a):
        if not (self._going_home and len(self._P)):
            self.flush()
            self.hold(SETTLE_MAX)
            rgb, P = self._picture(*a)
            if getattr(C, 'SELF_OUT', False):                # a wide hand reaches into the picture of what it holds
                self._skin = self._skin or Skin(self)
                P, n = self._skin.drop(P, self._measured())
                self.log('look_still', arm_points_dropped=n)
            return rgb, P
        x, y, z = np.meshgrid(np.arange(VIEW[0] + 0.15, VIEW[1], 0.05), np.arange(VIEW[2], VIEW[3], 0.05),
                              (0.0, 0.04, 0.08, 0.12))
        G = np.c_[x.ravel(), y.ravel(), z.ravel()]
        if self._see_home is None:
            self._see_home = self.camera_sees(C.home_vector(), G)
        while len(self._P) and self.camera_sees(self._measured(), G) < self._see_home:
            self._run(8)
        self.stats['looks_moving' if len(self._P) else 'looks_home'] += 1
        rgb, P = self._picture(*a)
        if self._skin is None:
            self._skin = Skin(self)
        P, n = self._skin.drop(P, self._measured())
        self.log('look_moving', left_s=round(len(self._P) * self._arm.ctrl_dt, 2), arm_points_dropped=n)
        return rgb, P

    # ---------------------------------------------------------------- contact
    def grasp(self, q_pre, at, closed_at, R, width, gap_open, close_s=0.5, lift=0.015, lift_s=0.5,
              check_before_lift=False, track_max=TRACK_MAX):
        """ur5e.py's grasp; the way in is one motion, and the hand is checked near the end of the lift."""
        mid = np.asarray(closed_at, float) + R[:, 0] * width / 2
        gap_open = min(gap_open, C.GAP_MAX)
        z_pre = self.fk(q_pre)[0][2]
        self._h, self._play, self._holding = None, 0.0, False
        tool = lambda gap: (0.0, self._arm.depth(gap))
        p0 = np.r_[mid[:2], z_pre]
        a, _, _ = self._ik(p0, R, self._arm_of(q_pre), tool(gap_open), 150)
        self.move_joints(self._pack(a, 0.0), 1.6, jaw=self.jaw(gap_open))
        self.play_tool(lambda s: p0 + min_jerk(s) * (mid - p0), lambda s: R, 1.0, tool_fn=lambda s: tool(gap_open))
        self.flush()
        self._settle(0.2)
        g1 = max(width - C.SQUEEZE, C.GAP_MIN)
        gfn = lambda s: gap_open + min_jerk(s / close_s) * (g1 - gap_open)
        now = lambda: self._arm.gap_of(self._arm.jaw_now())
        TwoFinger.play_tool(self, lambda s: mid, lambda s: R, close_s, jaw_fn=lambda s: self.jaw(gfn(s)),
                              tool_fn=lambda s: tool(max(gfn(s), now())))
        TwoFinger.play_tool(self, lambda s: mid, lambda s: R, 0.1, tool_fn=lambda s: tool(now()))
        self._settle(0.2)
        gap = now()
        self._h = max(gap, 0.0) / 2
        thr = g1 + GRASP_MARGIN
        if check_before_lift and not gap > thr:
            return Grasp(False, False, gap, None, self.tcp(), R, width, gap_open)
        g_tcp = self.tcp()
        self.move_line(g_tcp + [0, 0, lift], R, lift_s)
        self._run(len(self._P) - READ)
        for moving in (True, False):
            gap, track = now(), None if track_max is None else self._track()
            closed = gap > thr
            if not moving or (closed and (track is None or track < track_max)):
                break
            self.flush()
            self._arm.hold(0.2)
            self.stats['rechecks'] += 1
        self._holding = bool(closed)
        return Grasp(closed and (track_max is None or track < track_max), closed, gap, track, g_tcp, R, width,
                     gap_open)

    def relax(self, *a, **kw):
        self.flush()
        super().relax(*a, **kw)
        self.flush()

    def insert(self, xy, z_from, z_to, T, R, h_fn, search_axis, **kw):
        """As the contract; if the search along search_axis ends without a seat, the same square to it (C.SEARCH_2D)."""
        res = super().insert(xy, z_from, z_to, T, R, h_fn, search_axis, **kw)
        if res[0] or not getattr(C, 'SEARCH_2D', False):
            return res
        ax, tries = np.asarray(search_axis, float)[:2], list(res[3])
        up = self.tcp()
        self.move_line(np.r_[up[:2], min(z_from, up[2] + 0.010)], R, 0.5)
        other, worst = np.array([-ax[1], ax[0]]), res[2]
        for dx in (0.0025, -0.0025, 0.005, -0.005):
            z = float(self.tcp()[2])
            self.move_line(np.r_[np.asarray(xy, float)[:2] + dx * other, z], R, 0.4)
            seated, off, w, _ = super().insert(np.asarray(xy, float)[:2] + dx * other, z, z_to, 1.5, R, h_fn, search_axis, **{**kw, 'steps': ()})
            worst = max(worst, w)
            tries.append(dict(square_mm=dx * 1000, seated=bool(seated)))
            if seated:
                break
            up = self.tcp()
            self.move_line(np.r_[up[:2], up[2] + 0.006], R, 0.4)
        self.log('search_square', seated=bool(seated), tries=len(tries) - len(res[3]))
        return seated, off + dx * other, worst, tries

    def descend_compliant(self, *a, **kw):
        self.flush()
        self.hold(SETTLE_MAX)
        return super().descend_compliant(*a, **kw)

    def checkpoint(self, *a, **kw):
        if not self._going_home:
            self.flush()
        return super().checkpoint(*a, **kw)


def table_and_lights(spec, center):
    """Solver options, table and lights as the kit's sim.scene.base_spec."""
    spec.option.timestep = 0.002
    spec.option.cone = mujoco.mjtCone.mjCONE_ELLIPTIC
    spec.option.impratio = 10
    spec.option.integrator = mujoco.mjtIntegrator.mjINT_IMPLICITFAST
    spec.visual.global_.offwidth, spec.visual.global_.offheight = 1280, 960
    spec.stat.extent = 0.6
    spec.stat.center = list(center)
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


def start_sim(model, recorder=None):
    from sim.perception import Camera
    d = mujoco.MjData(model)
    d.qpos[:C.N] = C.A_HOME
    d.ctrl[:C.N] = C.A_HOME
    mujoco.mj_forward(model, d)
    arm = Arm(model, d)
    if recorder:
        arm.hooks.append(recorder.hook)
        recorder.begin(model, d, arm)
    return d, arm, Camera(model, 'cam')


def home_vector():
    jaw = float(np.interp(0.05, *_by_gap()[:2]))
    return np.r_[C.A_HOME[C.API[:4]], C.A_HOME[C.API[4]] - C.ROLL0, jaw, C.A_HOME[C.REST]]


def profile():
    """The robot constants the library and the kit's skills read, by module."""
    gaps, h = np.linspace(0, C.GAP_MAX, 18), home_vector()
    pads = dict(PAD_HALF_H=C.PAD_HALF_H, TCP_LOCAL=np.array([0.0, 0.0, -0.15]))
    wide = min(0.08, C.GAP_MAX - 0.002)
    return {'actions': dict(pads, HOME=h), 'actions.robot': dict(pads, HOME=h), 'actions2.watch': dict(SQUEEZE=C.SQUEEZE),
            'actions2.skills': dict(pads, _GAP=gaps, _CEN=gaps / 2, _WID=gaps, MAX_GRASP_WIDTH=wide),
            'lib5': dict(pads, PAD_HALF_W=C.PAD_HALF_W, HOME=h, ARM_HOME=h[:5], MAX_GRASP_WIDTH=wide,
                         _ARM_KEYS=(np.zeros(0, np.int64), 0.004))}


def use(c):
    C.__dict__.update(c.__dict__)
    C.home_vector = home_vector
    return C


ROBOT = SmoothTwoFinger
