"""Library v6, motion layer (PLAN.md, milestone 6): the kit's Robot with the same calls, but moves flow into each other
instead of starting and ending at rest, and a look is taken while the arm is still folding away. Skills and programs
do not change.

- Moves are queued as joint commands at the control rate. The next move's displacement is added to the end of the
  queued one, so the two overlap (a sum of minimum-jerk moves: position, speed and acceleration stay continuous). The
  overlap is the longest that keeps the hand within the blend radius of the path the two moves have one after the
  other (turning counts 5 cm per rad, the jaw by its gap).
- Calls that measure or touch (gap, tracking error, contact descents, closing or opening the jaw) run the queue out
  first: contacts happen exactly where the skills put them.
- A straight move down may end in contact: it is never cut short, and nothing blends out of it.
- A short sideways step after the jaw opens (off a knob, off a board) is finished before the hand rises.
- hold(T <= SETTLE_MAX) means "wait until settled": it ends when the encoders say the joints are still.
- home() is only queued. look() then runs it until the arm hides nothing of the work area, takes the picture there and
  removes the arm's own points at its measured pose; the next move blends in from that point.
- The servos are told in advance what speed and weight will ask of them; without it they trail by 34 ms x speed, their
  integral term winds up during a swing and the hand ends ~5 mm off (three misses in a row, tower seed 95107).
Reads the encoders, the camera and the robot's own model only. Idea of early target switching and of observing in
motion: AsyncRUA (arXiv 2612.35234); overlapping minimum-jerk moves: Flash and Henis 1991. No code copied."""
import mujoco
import numpy as np
from actions.robot import (GRASP_MARGIN, HOME, SQUEEZE, TRACK_MAX, Grasp, Robot)
from scipy.spatial import cKDTree
from sim.control import min_jerk, rot_err

BLEND_FREE = 0.015        # m: blend radius with an empty hand
BLEND_HELD = 0.008        # m: with something in the jaws
BLEND_NEAR = 0.003        # m: next to things: into a move down to a grasp or a place, out of a move straight up (the
#                           joints are ~0.02 rad off their commands during a swing, ~5 mm at the hand, on top of this)
FF_SPEED, FF_WEIGHT = True, True        # tell the servos in advance what speed and the arm's weight will ask of them
SETTLE_MAX = 0.5          # s: holds up to this long only wait for the arm to settle
HOVER = 0.2               # s: a wait this short with a part in the air is passed through
STILL = 0.03              # rad/s: joints slower than this (encoders) are still
STILL_TICKS = 3
CLEAR_S = 0.2             # s: at most this long to be clear of a part after stepping off it sideways
READ = 10                 # ticks before the end of the grasp's lift at which the hand is checked
DOWN = 0.002              # m: a straight move down by more than this may end in contact: never cut short
DQ_MAX = 4.0              # rad/s: no command moves a joint faster (the kit's IK can jump: 0.74 rad in one tick)
DQ_FREE = 3.0             # rad/s: a free joint move is not slower than this limit asks for...
T_MIN = 0.4               # s: ...nor shorter than this
VIEW6 = (-0.10, 0.40, -0.30, 0.30)      # work area that must be free to see (lib5 VIEW)
SEE_LOSS = 0.0             # share of the work area (0-12 cm high) the arm may hide more than it does folded
SKIN = 0.010              # m: camera points this close to the arm's surface are the arm


class ArmSkin:
    """Points spread over the surface of the arm's own meshes, for removing the arm from a picture at any pose."""

    def __init__(self, m, spacing=0.004, seed=0):
        rng = np.random.default_rng(seed)
        self.m, self.d, self.geoms = m, mujoco.MjData(m), []
        b, chain = m.body('moving_jaw_so101_v1').id, set()
        while b > 0:
            chain.add(b)
            b = int(m.body_parentid[b])
        for g in range(m.ngeom):
            if int(m.geom_bodyid[g]) not in chain or m.geom_type[g] != mujoco.mjtGeom.mjGEOM_MESH:
                continue
            k = m.geom_dataid[g]
            V = m.mesh_vert[m.mesh_vertadr[k]:m.mesh_vertadr[k] + m.mesh_vertnum[k]]
            F = m.mesh_face[m.mesh_faceadr[k]:m.mesh_faceadr[k] + m.mesh_facenum[k]]
            a, u, v = V[F[:, 0]], V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]
            area = np.linalg.norm(np.cross(u, v), axis=1) / 2
            n = max(20, int(area.sum() / spacing ** 2))
            i = rng.choice(len(F), n, p=area / area.sum())
            s, t = rng.random((2, n))
            over = s + t > 1
            s[over], t[over] = 1 - s[over], 1 - t[over]
            self.geoms.append((g, a[i] + s[:, None] * u[i] + t[:, None] * v[i]))

    def drop(self, P, q):
        """(P without the points within SKIN of the arm at joints q, how many were dropped)."""
        if not len(P) or not self.geoms:
            return P, 0
        self.d.qpos[:6] = q
        mujoco.mj_kinematics(self.m, self.d)
        S = np.vstack([self.d.geom_xpos[g] + X @ self.d.geom_xmat[g].reshape(3, 3).T for g, X in self.geoms])
        far = cKDTree(S).query(P, distance_upper_bound=SKIN)[0] > SKIN
        return P[far], int((~far).sum())


class SmoothRobot(Robot):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._P = np.empty((0, 6))        # joint commands still to be sent
        self._going_home = False
        self._holding = self._down = self._up = self._opened = self._step_off = False
        self._skin = self._see_home = None
        m = self._arm.m
        self._kp = m.actuator_gainprm[:5, 0].copy()          # servo stiffness and damping: on a real arm, measured once
        self._lag = m.dof_damping[:5] / self._kp             # with a swing (here 34 ms)
        self._ff, self._g = np.zeros(5), None
        self.stats = dict(blends=0, overlap_s=0.0, looks_moving=0, looks_home=0, jumps=0, rechecks=0)

    # ---------------------------------------------------------------- the queue
    def _end(self):
        return (self._P[-1] if len(self._P) else self._arm.q_des).copy()

    def _run(self, n=None):
        """Send the first n queued commands (all)."""
        n = len(self._P) if n is None else max(0, min(n, len(self._P)))
        for q in self._P[:n]:
            if self.time_limit is not None and self._arm.t > self.time_limit:
                raise TimeoutError(f'simulated time limit {self.time_limit} s reached (t={self._arm.t:.1f} s)')
            v = (q[:5] - self._arm.q_des[:5]) / self._arm.ctrl_dt
            self._feed(self._lag * v * FF_SPEED, q)
            self._arm.tick(q[:5].copy(), float(q[5]))
        self._P = self._P[n:]
        if not len(self._P):
            self._feed(np.zeros(5), self._arm.q_des)

    def _feed(self, ff, q):
        """Feed-forward through the servos' integral term, which then only has to correct what the model misses."""
        g = self._weight(q) / self._kp if FF_WEIGHT else np.zeros(5)
        self._arm.I = self._arm.I + ff - self._ff + (0 if self._g is None else g - self._g)
        self._ff, self._g = ff, g

    def _weight(self, q):
        """Joint torques that hold the empty arm still at q (its own model)."""
        d, m, out = self._arm.dk, self._arm.m, np.zeros(self._arm.m.nv)
        d.qpos[:6], d.qvel[:] = q, 0
        mujoco.mj_kinematics(m, d)
        mujoco.mj_comPos(m, d)
        mujoco.mj_comVel(m, d)
        mujoco.mj_rne(m, d, 0, out)
        return out[:5].copy()

    def flush(self):
        self._run()
        self._going_home = self._down = False

    def _dist(self, Q, ref):
        """Distance of each command in Q from the command ref: TCP (m) + turning * 5 cm, or the jaw gap if larger."""
        p0, R0 = self._arm.fk(ref)
        g0 = np.interp(ref[5], self._arm.jaw_q, self._arm.jaw_gap)
        out = np.empty(len(Q))
        for i, q in enumerate(Q):
            p, R = self._arm.fk(q)
            out[i] = np.linalg.norm(p - p0) + 0.05 * np.linalg.norm(rot_err(R, R0))
        return np.maximum(out, np.abs(np.interp(Q[:, 5], self._arm.jaw_q, self._arm.jaw_gap) - g0))

    def _limited(self, S):
        """S with every step a joint could not follow (an IK jump) spread over a minimum-jerk move of its own."""
        dt, prev, out = self._arm.ctrl_dt, self._end(), []
        for q in S:
            d = np.abs(q[:5] - prev[:5]).max()
            if d > DQ_MAX * dt:
                n = int(np.ceil(1.875 * d / (DQ_MAX * dt)))
                out += [prev + min_jerk(i / n) * (q - prev) for i in range(1, n)]
                self.stats['jumps'] += 1
            out.append(q)
            prev = q
        return np.array(out)

    def _add(self, S):
        """Queue the move S (n x 6 commands, starting from the queue's end), overlapping it with the queued one."""
        S = self._limited(S)
        a, b = self._arm.fk(self._end())[0], self._arm.fk(S[-1])[0]
        down = b[2] < a[2] - DOWN and np.linalg.norm(b[:2] - a[:2]) < 0.5 * (a[2] - b[2])
        up = b[2] > a[2] + DOWN and np.linalg.norm(b[:2] - a[:2]) < 0.5 * (b[2] - a[2])
        if self._down and not down:
            self.flush()                                     # leave a place only after having been there
        if self._step_off:                                   # stepped sideways off a part: be clear of it first
            self.flush()
            self._settle(CLEAR_S)
        step_off = self._opened and not up and np.linalg.norm(b - a) < 0.03
        self._opened = False
        if len(self._P):
            end = self._end()
            M = min(len(self._P), len(S))
            r = BLEND_NEAR if down or up or self._up else BLEND_HELD if self._holding else BLEND_FREE
            if self._going_home and not down:                             # folding away has no goal of its own: turn in mid-air
                m = self._turn(S, end, M)
            else:
                m = self._corner(S, end, M, r)
            self._run(len(self._P) - m)
            rest = np.vstack([self._P, np.tile(end, (len(S) - m, 1))])
            S = rest + (S - end)
            self.stats['blends'] += m > 0
            self.stats['overlap_s'] = round(self.stats['overlap_s'] + m * self._arm.ctrl_dt, 2)
        self._P, self._going_home, self._down, self._up = S, False, down, up
        self._step_off = step_off

    def _corner(self, S, end, M, r):
        """The longest overlap whose path stays within r of the two moves done one after the other."""
        A, B = self._P[-M:], S[:M]
        pa, pb = (np.array([self._arm.fk(q)[0] for q in Q]) for Q in (A, B))
        c, way = self._arm.fk(end)[0], cKDTree(np.vstack([pa, pb]))
        ta, tb = self._dist(A, end) - np.linalg.norm(pa - c, axis=1), self._dist(B, end) - np.linalg.norm(pb - c, axis=1)
        for m in range(M, 0, -max(1, M // 25)):
            x = pa[M - m:] + pb[:m] - c
            if (way.query(x)[0] + np.maximum(0, np.minimum(ta[M - m:], tb[:m]))).max() <= r:
                return m
        return 0

    def _turn(self, S, end, M):
        """The longest overlap for which the hand, on the joined path, stays above the lower of its two ends."""
        z_to = self._arm.fk(S[-1])[0][2]
        for m in range(M, 0, -max(1, M // 8)):
            rest = np.vstack([self._P[-m:], np.tile(end, (len(S) - m, 1))]) + (S - end)
            z = np.array([self._arm.fk(q)[0][2] for q in rest[::4]])
            if z.min() >= min(z[0], z_to) - 0.005:
                return m
        return 0

    # ---------------------------------------------------------------- state: planned, or measured after the queue is out
    @property
    def t(self):
        return self._arm.t + len(self._P) * self._arm.ctrl_dt

    @property
    def q(self):
        return self._end()

    def tcp(self):
        return self._arm.fk(self._end())[0]

    def _ready(self):
        """Before the encoders are read: a move that ends in contact runs out; folding away need not (nothing is
        held or touched); any other move runs on to within a blend radius of its end."""
        if self._down:
            self.flush()
        elif not self._going_home:
            self._near_end()

    def _near_end(self):
        """Run a move on to where the next one may start to blend in."""
        n = min(len(self._P), 80)
        if n:
            left = self._dist(self._P[-n:], self._end())
            k = int(np.argmax(left <= (BLEND_HELD if self._holding else BLEND_FREE)))
            self._run(len(self._P) - max(READ, n - k))

    def tcp_measured(self):
        if not self._going_home:                             # skills compare it with tcp(), the end of the last move
            self.flush()
        return super().tcp_measured()

    def tracking_error(self):
        """Encoders against the command being sent now (not against the end of the queue)."""
        self._ready()
        return float(np.linalg.norm(Robot.tcp_measured(self) - self._arm.fk(self._arm.q_des)[0]))

    def gap(self):
        self._ready()
        return super().gap()

    def servo_effort(self):
        self._ready()
        return super().servo_effort()

    # ---------------------------------------------------------------- motion
    def _n(self, T):
        return max(1, int(round(T / self._arm.ctrl_dt)))

    def move_joints(self, q, T, jaw=None):
        self._budget(T)
        q0, q1 = self._end(), self._end()
        q1[:5] = np.asarray(q, float)[:5]
        q1[5] = q0[5] if jaw is None else jaw
        if not self._holding:                                # the kit's times are fixed, whatever the distance
            T = min(T, max(T_MIN, 1.875 * np.abs(q1 - q0).max() / DQ_FREE))
        s = np.array([min_jerk(i / self._n(T)) for i in range(1, self._n(T) + 1)])[:, None]
        S = q0 + s * (q1 - q0)
        if np.abs(q1[:5] - q0[:5]).max() < 1e-6:            # the jaw alone: where the skill put the hand, not before
            self.flush()
            self._P = S
            self.flush()
        else:
            self._add(S)

    def follow(self, p_fn, R_fn, T, jaw_fn=None, max_pos_err=0.004, w_rot=0.25):
        self._budget(T)
        n, q, worst, S = self._n(T), self._end(), 0.0, []
        jaw = q[5]
        for i in range(1, n + 1):
            q, ep, _ = self._arm.ik(p_fn(i / n), R_fn(i / n), q, w_rot=w_rot)
            worst = max(worst, ep)
            q[5] = jaw if jaw_fn is None else jaw_fn(i / n)
            S.append(q.copy())
        if jaw_fn is not None:
            self.flush()
        self._add(np.array(S))
        return worst <= max_pos_err, worst

    def move_line(self, p, R, T, jaw_fn=None, w_rot=0.25):
        p0, p1 = self.tcp(), np.asarray(p, float)
        return self.follow(lambda s: p0 + min_jerk(s) * (p1 - p0), lambda s: R, T, jaw_fn, w_rot=w_rot)

    def hold(self, T, jaw=None):
        self._budget(T)
        if self._holding and not self._down and T <= HOVER and jaw is None and len(self._P):
            return self._near_end()                          # over the place: no need to stand still there
        self.flush()
        if T > SETTLE_MAX or jaw is not None:
            return self._arm.hold(T, jaw)
        self._settle(T)

    def _settle(self, T):
        """Wait until the encoders say the joints are still, at most T."""
        q0, still = self._d.qpos[:6].copy(), 0
        for _ in range(int(round(T / self._arm.ctrl_dt))):
            self._arm.hold(self._arm.ctrl_dt)
            q1 = self._d.qpos[:6].copy()
            still = still + 1 if np.abs(q1 - q0).max() / self._arm.ctrl_dt < STILL else 0
            q0 = q1
            if still >= STILL_TICKS:
                return

    def open(self, gap, T=0.3):
        self.move_joints(self._end(), T, jaw=self.jaw(gap))
        self._holding, self._opened = False, True

    def home(self, T=1.5, settle=0.4):
        self.move_joints(HOME, T, jaw=HOME[5])
        self._going_home, self._holding = True, False

    # ---------------------------------------------------------------- camera
    def _grid(self):
        x, y, z = np.meshgrid(np.arange(VIEW6[0] + 0.15, VIEW6[1], 0.05), np.arange(VIEW6[2], VIEW6[3], 0.05), (0.0, 0.04, 0.08, 0.12))
        return np.c_[x.ravel(), y.ravel(), z.ravel()]

    def look(self, *a):
        if not (self._going_home and len(self._P)):
            self.flush()
            self.hold(SETTLE_MAX)
            return super().look(*a)
        G = self._grid()
        if self._see_home is None:
            self._see_home = self.camera_sees(HOME, G)
        while len(self._P) and self.camera_sees(self._d.qpos[:6].copy(), G) < self._see_home - SEE_LOSS:
            self._run(8)
        self.stats['looks_moving' if len(self._P) else 'looks_home'] += 1
        rgb, P = super().look(*a)
        if self._skin is None:
            self._skin = ArmSkin(self._arm.m)
        P, n = self._skin.drop(P, self._d.qpos[:6].copy())
        self.log('look_moving', left_s=round(len(self._P) * self._arm.ctrl_dt, 2), arm_points_dropped=n)
        return rgb, P

    # ---------------------------------------------------------------- contact
    def grasp(self, q_pre, at, closed_at, R, width, gap_open, close_s=0.5, lift=0.015, lift_s=0.5,
              check_before_lift=False, track_max=TRACK_MAX):
        """The kit's grasp; the way in is one motion, and the hand is checked near the end of the lift, not after it."""
        self.move_joints(q_pre, 1.6, jaw=self.jaw(gap_open))
        self.move_line(at, R, 1.0)
        self.flush()
        jc, j0, g0, g1 = self.jaw(width - SQUEEZE), self._end()[5], np.asarray(at, float), np.asarray(closed_at, float)
        self.follow(lambda u: g0 + min_jerk(u) * (g1 - g0), lambda u: R, close_s,
                    jaw_fn=lambda u: j0 + min_jerk(u) * (jc - j0))
        self.hold(0.3)
        thr = width - SQUEEZE + GRASP_MARGIN
        if check_before_lift and not self.gap() > thr:
            return Grasp(False, False, self.gap(), None, g1, R, width, gap_open)
        self.move_line(g1 + [0, 0, lift], R, lift_s)
        self._run(len(self._P) - READ)
        for moving in (True, False):                         # a hand that looks wrong while moving is checked at rest
            gap, track = Robot.gap(self), None
            if track_max is not None:
                track = float(np.linalg.norm(self._arm.fk(self._d.qpos[:6].copy())[0] - self._arm.fk(self._arm.q_des)[0]))
            closed = gap > thr
            if not moving or (closed and (track_max is None or track < track_max)):
                break
            self.flush()
            self._arm.hold(0.2)
            self.stats['rechecks'] += 1
        self._holding = bool(closed)
        return Grasp(closed and (track_max is None or track < track_max), closed, gap, track, g1, R, width, gap_open)

    def relax(self, *a, **kw):
        self.flush()
        super().relax(*a, **kw)
        self.flush()

    def descend_compliant(self, *a, **kw):
        self.flush()
        self.hold(SETTLE_MAX)                                # contact search starts from rest
        return super().descend_compliant(*a, **kw)

    def checkpoint(self, *a, **kw):
        if not self._going_home:                             # a stage is done when its last move is
            self.flush()
        return super().checkpoint(*a, **kw)
