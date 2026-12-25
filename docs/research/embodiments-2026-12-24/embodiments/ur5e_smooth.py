"""The UR5e layer with moves that flow into each other: a subclass of ur5e.UR5eRobot (which stays as it was gated).

Idea and most of the logic from the parent session's smooth6.py (branch claude/upbeat-cray-58zfyl, 2638adee), written
for this arm: moves are queued as joint commands and the next one's displacement is added to the end of the present
one; home is only queued and look() takes its picture as soon as the arm hides nothing; short holds end when the
encoders are still. What touches a part (closing, opening, compliant descents) runs from an empty queue.
Different here: the TCP depends on the grip (ur5e.py), the joint limits are the UR5e's, the servo needs no integral
term (speed is fed forward in Arm.tick), and a step off a part that the open finger absorbs is no move at all."""
import mujoco
import numpy as np
from scipy.spatial import cKDTree

from actions.robot import GRASP_MARGIN, TRACK_MAX, Grasp, Robot
from sim.control import min_jerk, rot_err

from . import ur5e as U
from .ur5e import base_spec, home_vector, profile, start_sim  # noqa: F401  (the runner takes them from this module)

BLEND_FREE, BLEND_HELD, BLEND_NEAR = 0.015, 0.008, 0.003     # m: how far overlapping may cut a corner: empty hand,
#                                                              with a part, next to things (the parent's values)
SETTLE_MAX, HOVER = 0.5, 0.2
STILL, STILL_TICKS = 0.02, 3                                 # rad/s (arm joints and jaw), ticks
READ = 10
DOWN = 0.002
DQ_MAX = np.pi                                               # rad/s: the UR5e's joint speed limit (data sheet)
DQ_PATH, STRETCH_MAX = 2.8, 2.5                              # rad/s: paths planned faster are slowed; factor
DQ_SUM = 3.0                                                 # rad/s: overlapping moves together
DQ_FREE, T_MIN = 1.6, 0.4                                    # rad/s: free moves; at 0.6 m that is the typical 1 m/s
VIEW = (-0.10, 0.40, -0.30, 0.30)
SKIN = 0.012                                                 # m: camera points this close to the arm are the arm


class Skin:
    """Points over the surface of the robot's own visual meshes, to remove the robot from a picture at any pose."""

    def __init__(self, robot, spacing=0.006):
        m, rng = robot._arm.m, np.random.default_rng(0)
        self.robot, self.d, self.geoms = robot, mujoco.MjData(m), []
        root = m.body('base').id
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

    def drop(self, P, q):
        if not len(P):
            return P, 0
        self.robot._pose_model(self.d, q)
        S = np.vstack([self.d.geom_xpos[g] + X @ self.d.geom_xmat[g].reshape(3, 3).T for g, X in self.geoms])
        far = cKDTree(S).query(P, distance_upper_bound=SKIN)[0] > SKIN
        return P[far], int((~far).sum())


class SmoothUR5e(U.UR5eRobot):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._P = np.empty((0, 7))                           # commands still to be sent: 6 arm joints, jaw
        self._going_home = self._holding = self._down = self._up = self._opened = self._step_off = False
        self._skin = self._see_home = None
        self.stats = dict(blends=0, overlap_s=0.0, looks_moving=0, looks_home=0, jumps=0, stretched=0, rechecks=0)

    # ---------------------------------------------------------------- the queue
    def _end(self):
        return self._P[-1].copy() if len(self._P) else np.r_[self._arm.a_des, self._arm.jaw_des]

    def _run(self, n=None):
        n = len(self._P) if n is None else max(0, min(n, len(self._P)))
        for c in self._P[:n]:
            if self.time_limit is not None and self._arm.t > self.time_limit:
                raise TimeoutError(f'simulated time limit {self.time_limit} s reached (t={self._arm.t:.1f} s)')
            self._arm.tick(c[:6].copy(), float(c[6]))
        self._P = self._P[n:]

    def flush(self):
        self._run()
        self._going_home = self._down = False

    def _pinch(self, c):
        """The point between the pads and the hand's orientation (whatever is held) for a command."""
        return self._fk(c[:6], (0.0, 0.15))

    def _points(self, Q):
        return np.array([self._pinch(c)[0] for c in Q])

    def _dist(self, Q, ref):
        p0, R0 = self._pinch(ref)
        out = np.empty(len(Q))
        for i, c in enumerate(Q):
            p, R = self._pinch(c)
            out[i] = np.linalg.norm(p - p0) + 0.05 * np.linalg.norm(rot_err(R, R0))
        g = np.array([self._arm.gap_of(c[6]) for c in Q])
        return np.maximum(out, np.abs(g - self._arm.gap_of(ref[6])))

    def _limited(self, S):
        dt, prev, out = self._arm.ctrl_dt, self._end(), []
        k = np.abs(np.diff(np.vstack([prev, S])[:, :6], axis=0)).max() / (DQ_PATH * dt)
        if 1 < k <= STRETCH_MAX:                             # a path a little too fast: all of it slower, evenly
            x, y = np.arange(len(S) + 1), np.vstack([prev, S])
            S = np.array([np.interp(np.linspace(0, len(S), int(np.ceil(k * len(S))) + 1)[1:], x, y[:, j])
                          for j in range(7)]).T
            self.stats['stretched'] += 1
        for c in S:
            d = np.abs(c[:6] - prev[:6]).max()
            if d > DQ_MAX * dt:
                n = int(np.ceil(1.875 * d / (DQ_MAX * dt)))
                out += [prev + min_jerk(i / n) * (c - prev) for i in range(1, n)]
                self.stats['jumps'] += 1
            out.append(c)
            prev = c
        return np.array(out)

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
                if np.abs(np.diff(X[:, :6], axis=0)).max() / self._arm.ctrl_dt <= DQ_SUM:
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
        return self._pack(e[:6], e[6])

    def tcp(self):
        e = self._end()
        return self._fk(e[:6], self._tool(e[6]))[0]

    def _now_R(self):
        return self._fk(self._end()[:6], (0.0, 0.0))[1]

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
        return float(np.linalg.norm(self._fk(self._d.qpos[:6].copy(), tool)[0] - self._fk(self._arm.a_des, tool)[0]))

    def tracking_error(self):
        self._ready()
        return self._track()

    def gap(self):
        self._ready()
        return super().gap()

    # ---------------------------------------------------------------- motion
    def _n(self, T):
        return max(1, int(round(T / self._arm.ctrl_dt)))

    def move_joints(self, q, T, jaw=None):
        self._budget(T)
        e = self._end()
        a1 = self._arm_of(q)
        if len(np.asarray(q)) <= 6:
            a1[4] = e[4]
        c1 = np.r_[a1, e[6] if jaw is None else jaw]
        if not self._holding:
            T = min(T, max(T_MIN, 1.875 * np.abs(c1 - e).max() / DQ_FREE))
        T = max(T, 1.875 * np.abs(c1[:6] - e[:6]).max() / DQ_PATH)       # the skills' times ignore the distance
        s = np.array([min_jerk(i / self._n(T)) for i in range(1, self._n(T) + 1)])[:, None]
        self._add(e + s * (c1 - e))

    def play_tool(self, p_fn, R_fn, T, jaw_fn=None, w_rot=0.25, tool_fn=None):
        """As ur5e.py, but queued. A path that works the jaw runs at once, from an empty queue (contact)."""
        if jaw_fn is not None:
            self.flush()
            return super().play_tool(p_fn, R_fn, T, jaw_fn, w_rot, tool_fn)
        self._budget(T)
        e, n, worst, S = self._end(), self._n(T), 0.0, []
        a, tool = e[:6], self._tool(e[6])
        for i in range(1, n + 1):
            s = T * i / n
            a, ep, _ = self._ik(p_fn(s), R_fn(s), a, tool if tool_fn is None else tool_fn(s), w_rot=w_rot)
            worst = max(worst, ep)
            S.append(np.r_[a, e[6]])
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
        return np.r_[self._d.qpos[:6], self._arm.jaw_now()]

    def _settle(self, T):
        q0, still = self._enc(), 0
        for _ in range(int(round(T / self._arm.ctrl_dt))):
            self._arm.hold(self._arm.ctrl_dt)
            q1 = self._enc()
            still = still + 1 if np.abs(q1 - q0).max() / self._arm.ctrl_dt < STILL else 0
            q0 = q1
            if still >= STILL_TICKS:
                return

    def open(self, gap, T=0.3):
        self.flush()
        super().open(gap, T)
        self._holding, self._opened = False, True

    def home(self, T=1.5, settle=0.4):
        self._holding = False
        self._rise()
        self.move_joints(self._pack(U.A_HOME, 0.0), T, jaw=self._arm.jaw_of(0.05))
        self._h, self._play, self._going_home = None, 0.0, True

    # ---------------------------------------------------------------- camera
    def _measured(self):
        return self._pack(self._d.qpos[:6].copy(), self._arm.jaw_now())

    def look(self, *a):
        if not (self._going_home and len(self._P)):
            self.flush()
            self.hold(SETTLE_MAX)
            return super().look(*a)
        x, y, z = np.meshgrid(np.arange(VIEW[0] + 0.15, VIEW[1], 0.05), np.arange(VIEW[2], VIEW[3], 0.05),
                              (0.0, 0.04, 0.08, 0.12))
        G = np.c_[x.ravel(), y.ravel(), z.ravel()]
        if self._see_home is None:
            self._see_home = self.camera_sees(U.home_vector(), G)
        while len(self._P) and self.camera_sees(self._measured(), G) < self._see_home:
            self._run(8)
        self.stats['looks_moving' if len(self._P) else 'looks_home'] += 1
        rgb, P = super().look(*a)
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
        gap_open = min(gap_open, U.GAP_MAX)
        z_pre = self.fk(q_pre)[0][2]
        self._h, self._play, self._holding = None, 0.0, False
        tool = lambda gap: (0.0, self._arm.depth(gap))
        p0 = np.r_[mid[:2], z_pre]
        a, _, _ = self._ik(p0, R, self._arm_of(q_pre), tool(gap_open), 150)
        self.move_joints(self._pack(a, 0.0), 1.6, jaw=self.jaw(gap_open))
        self.play_tool(lambda s: p0 + min_jerk(s) * (mid - p0), lambda s: R, 1.0, tool_fn=lambda s: tool(gap_open))
        self.flush()
        self._settle(0.2)
        g1 = max(width - U.SQUEEZE, U.GAP_MIN)
        gfn = lambda s: gap_open + min_jerk(s / close_s) * (g1 - gap_open)
        now = lambda: self._arm.gap_of(self._arm.jaw_now())
        U.UR5eRobot.play_tool(self, lambda s: mid, lambda s: R, close_s, jaw_fn=lambda s: self.jaw(gfn(s)),
                              tool_fn=lambda s: tool(max(gfn(s), now())))
        U.UR5eRobot.play_tool(self, lambda s: mid, lambda s: R, 0.1, tool_fn=lambda s: tool(now()))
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

    def descend_compliant(self, *a, **kw):
        self.flush()
        self.hold(SETTLE_MAX)
        return super().descend_compliant(*a, **kw)

    def checkpoint(self, *a, **kw):
        if not self._going_home:
            self.flush()
        return super().checkpoint(*a, **kw)


ROBOT = SmoothUR5e
