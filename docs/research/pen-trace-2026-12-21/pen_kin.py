"""The pen holder on the kit's arm model, and the planner that turns a sheet round into joint paths. Used by pen.py
(the real arm and the simulated rig), measure_test.py and pen_predict-style checks. No command-line parsing at
import.

The kit (so101-viz v2d_demo) is found from $V2D_DEMO, else the current folder, else the owner's checkout
(~/Documents/Code/so101-viz/v2d_demo), else the cloud copy; it is only read.

The holder: a block clamped between the jaws, with a sleeve leaning NECK_DEG from the gripper's -z toward its +y
(side +1) or -y (side -1). The pen slides freely in it and rests on the paper under its own weight and a clip's, so
the mark it leaves is where the pen's axis meets the paper, whatever the height. Planning puts a virtual tip PRELOAD
beyond the paper on that axis (as pen_predict.py did); the free pen would hang `slack` below the paper, so it is
pushed up by that much while drawing and lifts off once the arm backs off more than that along the axis.
"""
import json
import os
import sys
from dataclasses import asdict, dataclass

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pen_layout as PL  # noqa: E402


def find_kit(path=None):
    cands = [path, os.environ.get('V2D_DEMO'), os.getcwd(), os.path.expanduser('~/Documents/Code/so101-viz/v2d_demo'),
             '/home/user/aebatirel/so101-home/v2d_demo']
    for p in cands:
        if p and os.path.isfile(os.path.join(p, 'home', 'rig.py')):
            return os.path.abspath(p)
    raise SystemExit('cannot find the kit (so101-viz/v2d_demo): run from v2d_demo/, or set V2D_DEMO')


KIT = find_kit()
if KIT not in sys.path:
    sys.path.insert(0, KIT)
import mujoco  # noqa: E402
from scipy.optimize import least_squares  # noqa: E402
from home.rig import Kin, arm_spec  # noqa: E402

D2R = np.pi / 180
N_ARM = 5
PRELOAD = 0.005          # planning only: the virtual tip this far beyond the paper along the axis
Z_PAPER = 0.0001         # paper on the table
PEN_SPEED = 0.005        # m/s while drawing (the seam test's weld travel)
STEP = 0.002             # IK sample spacing along a stroke (m)
CLEAR = 0.002            # holder and arm this far from the table at least
TABLE_MARGIN = 0.020     # contacts with the table are looked for this far out (clearances above it read as this;
                         # wide enough that a touch-off finding the real arm lower still sees the true distance)
SELF_CLEAR = 0.004       # the pen and sleeve this far from the arm's own links
LIFT = (0.022, 0.018, 0.015)   # back off this far along the axis between strokes (first that works)
T_APPROACH = 0.8         # s, lifted -> touching (and back)
T_SETTLE = 0.3           # s still on the paper before a stroke starts
OMEGA_AIR = 0.6          # rad/s peak joint speed of moves in the air (min-jerk)
LIMIT_MARGIN_DEG = 3.5   # plan this far inside each joint's range (the kit's margin: zeros known to a few deg)
PUSH_DEG = 10.0          # sheet W: the seam test's torch axis, 45 deg work angle, 10 deg push
WORK_DEG = 45.0
VERT = np.array([0, 0, -1.0])


@dataclass
class Holder:
    """The printed holder and the pen in it (gripper frame of the kit model, metres). Saved as pen_holder.json in the
    calibration folder; edit it if the print or the pen differ."""
    neck_deg: float = 45.0      # sleeve's lean from the gripper's -z
    side: int = 1               # +1: leaning toward the gripper's +y; -1: toward -y
    axis_x: float = -0.002      # pen axis mid-way between the jaw faces (fixed jaw -8 mm, moving +4 mm at 12 mm)
    sleeve_z: float = -0.1175   # where the axis leaves the block: 30 mm beyond the kit's TCP, 13 mm past the fingertips
    sleeve_len: float = 0.035
    l_tip: float = 0.060        # from there to the paper along the axis, while drawing
    slack: float = 0.010        # the free pen hangs this far below the paper (it is pushed up this much while drawing)
    pen_up: float = 0.095       # pen (and clip) above the sleeve's start, for the clearance check
    pen_d: float = 0.009        # pen barrel
    mass: float = 0.045         # holder + pen + clip
    jaw_gap: float = 0.012      # the block's width between the jaws

    @property
    def u(self):
        be = self.neck_deg * D2R
        return np.cos(be) * np.array([0, 0, -1.0]) + self.side * np.sin(be) * np.array([0, 1.0, 0])

    @property
    def e(self):
        return np.array([self.axis_x, 0.0, self.sleeve_z])

    @property
    def tip_out(self):
        """How far the free pen sticks out past the sleeve's lower end (set the clip for this)."""
        return self.l_tip + self.slack - self.sleeve_len


def load_holder(calib_dir, write=True):
    path = os.path.join(calib_dir, 'pen_holder.json')
    if os.path.exists(path):
        return Holder(**json.load(open(path)))
    h = Holder()
    if write and os.path.isdir(calib_dir):
        json.dump(asdict(h), open(path, 'w'), indent=1)
    return h


def add_pen_tool(spec, h, contype):
    """The holder and pen on the gripper body. Returns (u, virtual tip) in the gripper frame."""
    u, e = h.u, h.e
    tip = e + (h.l_tip + PRELOAD) * u
    body = spec.body('gripper').add_body(name='tool', pos=[0, 0, 0])
    body.explicitinertial = True
    body.mass = h.mass
    body.ipos = list(e + 0.01 * u)
    body.inertia = [2e-5, 2e-5, 3e-6]
    kw = dict(contype=contype, conaffinity=contype, rgba=[0.2, 0.45, 0.85, 1], group=1)
    body.add_geom(name='tool_block', type=mujoco.mjtGeom.mjGEOM_BOX, size=[0.006, 0.009, 0.029],
                  pos=[h.axis_x, 0, -0.089], **kw)                     # z -0.060 .. -0.118 (the jaws and a little past)
    body.add_geom(name='tool_sleeve', type=mujoco.mjtGeom.mjGEOM_CAPSULE, size=[0.007, 0, 0],
                  fromto=list(e) + list(e + h.sleeve_len * u), **kw)
    body.add_geom(name='tool_pen', type=mujoco.mjtGeom.mjGEOM_CAPSULE, size=[h.pen_d / 2, 0, 0],
                  fromto=list(e + h.sleeve_len * u) + list(e + (h.l_tip - 0.012) * u), **kw)
    body.add_geom(name='tool_pen_point', type=mujoco.mjtGeom.mjGEOM_CAPSULE, size=[0.0012, 0, 0],
                  fromto=list(e + (h.l_tip - 0.012) * u) + list(e + h.l_tip * u), contype=0, conaffinity=0,
                  rgba=[0.1, 0.1, 0.1, 1], group=1)
    body.add_geom(name='tool_pen_up', type=mujoco.mjtGeom.mjGEOM_CAPSULE, size=[h.pen_d / 2, 0, 0],
                  fromto=list(e - 0.016 * u) + list(e - h.pen_up * u), **kw)
    body.add_site(name='tooltip', pos=list(tip), size=[0.001] * 3)
    return u, tip


class PenKin:
    """The arm with the holder: forward kinematics of the pen's axis, IK with the axis exact, clearance."""

    def __init__(self, h=None, limits=None):
        self.h = h or Holder()
        spec = arm_spec()
        self.u_g, self.tip_g = add_pen_tool(spec, self.h, 1)
        self.m = spec.compile()
        self.d = mujoco.MjData(self.m)
        m = self.m
        self.gid = m.body('gripper').id
        arm_bodies = {m.body(n).id for n in ('upper_arm', 'lower_arm', 'wrist', 'gripper', 'moving_jaw_so101_v1',
                                              'tool')}
        for g in range(m.ngeom):       # the gripper's collision hulls are off in the kit (grasping); on for clearance
            if m.geom_bodyid[g] in arm_bodies and m.geom_group[g] == 3:
                m.geom_contype[g] = m.geom_conaffinity[g] = 1
        m.geom_margin[m.geom('table').id] = TABLE_MARGIN
        self.table = {m.geom('table').id}
        self.robot = {g for g in range(m.ngeom) if m.geom_bodyid[g] in arm_bodies and m.geom_contype[g]}
        tool = m.body('tool').id
        self.pen_geoms = [m.geom(n).id for n in ('tool_pen_up', 'tool_sleeve', 'tool_pen')]
        links = {m.body(n).id for n in ('base', 'shoulder', 'upper_arm', 'lower_arm', 'wrist')}
        self.link_geoms = [g for g in range(m.ngeom) if m.geom_bodyid[g] in links and m.geom_group[g] == 3
                           and m.geom_bodyid[g] != tool]
        lo, hi = m.jnt_range[:N_ARM, 0] + 0.01, m.jnt_range[:N_ARM, 1] - 0.01
        if limits is not None:                    # the real arm's ranges (servo calibration), less the kit's margin
            mg = LIMIT_MARGIN_DEG * D2R
            lo, hi = np.maximum(lo, np.asarray(limits[0]) + mg), np.minimum(hi, np.asarray(limits[1]) - mg)
        self.lo, self.hi = lo, hi
        self.depth = None                         # f(xy) -> m: the touch-off's height error (pen.py)
        self.jaw = Kin().q_for_gap(self.h.jaw_gap)
        rng = np.random.default_rng(0)            # the seed poses of seam_test.py / pen_predict.py, in the same order
        self.seeds = [rng.uniform(m.jnt_range[:N_ARM, 0] + 0.01, m.jnt_range[:N_ARM, 1] - 0.01) for _ in range(14)]
        for roll in (-2.5, -1.2, 0.0, 1.2, 2.5):
            for flex in (0.4, 1.2):
                self.seeds.append(np.array([0.0, -0.3, 0.9, flex, roll]))

    def _set(self, q):
        self.d.qpos[:N_ARM] = q[:N_ARM]
        self.d.qpos[5] = self.jaw
        mujoco.mj_kinematics(self.m, self.d)

    def fk(self, q):
        """(virtual tip, pen axis) in the robot frame."""
        self._set(q)
        R, p = self.d.xmat[self.gid].reshape(3, 3), self.d.xpos[self.gid]
        return p + R @ self.tip_g, R @ self.u_g

    def mark(self, q):
        """Where the pen's axis meets the paper (x, y)."""
        tip, u = self.fk(q)
        return (tip + (Z_PAPER - tip[2]) / u[2] * u)[:2]

    def free_tip_z(self, q, model=False):
        """Height of the free-hanging pen's tip above the table (negative: it rests on the paper). With a measured
        height error (self.depth, from the touch-off: the real pen is that much higher than the model's at that
        spot) it is the real arm's expected height, unless model."""
        tip, u = self.fk(q)
        z = float((tip + (self.h.slack - PRELOAD) * u)[2])
        if model or self.depth is None:
            return z
        return z + self.depth_at((tip + (Z_PAPER - tip[2]) / u[2] * u)[:2])

    def depth_at(self, xy):
        """How much higher (m) the real pen is than the model's at xy (0 without a touch-off)."""
        return 0.0 if self.depth is None else float(self.depth(np.asarray(xy, float)[:2]))

    def clearance(self, q, model=False):
        """The arm and holder's distance from the table (capped at TABLE_MARGIN). With a touch-off's height error
        (self.depth) it is the real arm's, unless model: a plan made deeper for a real arm that sits higher is not
        closer to the real table."""
        self._set(q)
        mujoco.mj_collision(self.m, self.d)
        dmin = TABLE_MARGIN               # no contact within the table's margin: at least this far
        for i in range(self.d.ncon):
            c = self.d.contact[i]
            if (c.geom1 in self.table and c.geom2 in self.robot) or (c.geom2 in self.table and c.geom1 in self.robot):
                dmin = min(dmin, float(c.dist))
        if model or self.depth is None:
            return dmin
        return dmin + self.depth_at(self.mark(q))

    def table_distance(self, q, cap=0.05):
        """The model arm and holder's signed distance from the table (negative: into it), up to cap; not limited to
        the table's contact margin as clearance() is."""
        self._set(q)
        return min(mujoco.mj_geomDistance(self.m, self.d, t, g, cap, None) for t in self.table for g in self.robot)

    def self_clearance(self, q):
        """The pen and sleeve's distance from the arm's links (base to wrist), in their collision hulls."""
        self._set(q)
        mujoco.mj_forward(self.m, self.d)
        return min(mujoco.mj_geomDistance(self.m, self.d, a, b, 0.05, None) for a in self.pen_geoms
                   for b in self.link_geoms)

    def ik(self, p, ax, q0):
        def res(q):
            tp, u = self.fk(q)
            return np.r_[(tp - p) / 0.001, (u - ax) / 0.01745]
        q0 = np.clip(np.asarray(q0, float)[:N_ARM], self.lo, self.hi)
        s = least_squares(res, q0, bounds=(self.lo, self.hi), xtol=1e-10, ftol=1e-10, max_nfev=200)
        tp, u = self.fk(s.x)
        return s.x, float(np.linalg.norm(tp - p)), float(np.degrees(np.arccos(np.clip(u @ ax, -1, 1))))

    @staticmethod
    def ok(perr, ang):
        return perr < 0.0002 and ang <= 0.5

    def branches(self, p, ax, hint=None):
        """Distinct IK solutions within the limits and clear of the table."""
        sols = []
        pan = -np.arctan2(p[1], p[0])
        starts = [q for q in (hint or [])]
        for q0 in self.seeds:
            q0 = q0.copy()
            q0[0] = pan
            starts.append(q0)
        for q0 in starts:
            q, pe, an = self.ik(p, ax, q0)
            if self.ok(pe, an) and self.clearance(q) >= CLEAR and all(np.abs(q - s).max() > 0.1 for s in sols):
                sols.append(q)
        return sols

    def follow(self, tips, ax, q_start):
        """Warm-started IK along the tips; stops at the first one out of reach, too close, or a jump over 5 deg."""
        Q, q = [], q_start
        for k, p in enumerate(tips):
            q1, pe, an = self.ik(p, ax, q)
            if not self.ok(pe, an):
                return Q, 'out of reach'
            if k and np.abs(q1 - q).max() > 5 * D2R:
                return Q, 'joint jump (branch flip)'
            if self.clearance(q1) < CLEAR:
                return Q, 'too close to the table'
            Q.append(q1)
            q = q1
        return Q, None

    def line_ik(self, p0, p1, ax, q, n=6):
        Q = []
        for i in range(1, n + 1):
            q, pe, an = self.ik(p0 + (p1 - p0) * i / n, ax, q)
            if not self.ok(pe, an):
                return None
            Q.append(q)
        return Q


# ------------------------------------------------------------------------------------------------ what to draw
def tip_for(P, ax, dz=0.0):
    """The virtual tip for a mark at P (on the paper) with the pen along ax; dz: the real arm is that much higher
    than the model here (touch-off), so the tip goes that much deeper (along the axis: the mark stays put)."""
    ax = np.asarray(ax, float)
    return np.r_[np.asarray(P, float)[:2], Z_PAPER] + (PRELOAD + dz / abs(ax[2])) * ax


def axis_w(t, n_v):
    aw = -PL.unit(np.array([0, 0, 1.0]) + np.r_[n_v, 0])
    return PL.unit(np.cos(PUSH_DEG * D2R) * aw + np.sin(PUSH_DEG * D2R) * np.r_[t, 0])


def axis_for(sheet, line):
    """Sheet V: the pen vertical. Sheet W: along the seam test's torch axis for that line (its crosses too)."""
    if sheet == 'V' or line is None:
        return VERT.copy()
    return axis_w(line['t'], line['n_v'])


def round_items(sheet, rnd, commands=None):
    """What a round draws, in order of groups: [dict(group, name, kind, P0, P1 (commanded marks, m), axis, target
    (the printed or wanted mark endpoints), line)]. Round 1: each line with its start and end cross (two strokes
    each), then sheet V's corner crosses. Round 2: the corrected copies (commands: {copy name: (P0, P1)} commanded
    endpoints; default uncorrected) and the slip-check crosses (an x at the same commanded point as a round-1 +)."""
    lns = {ln['name']: ln for ln in PL.lines(sheet)}
    groups = []
    if rnd == 1:
        for name, ln in lns.items():
            ax = axis_for(sheet, ln)
            c0, c1 = ln['p0'] - PL.CROSS_GAP * ln['t'], ln['p1'] + PL.CROSS_GAP * ln['t']
            g = []
            for cn, P in ((f'{name}.start', c0),):
                g += [dict(name=f'{cn}/{k}', cross=cn, kind='stroke', P0=a, P1=b, axis=ax, target=(a, b), line=name)
                      for k, (a, b) in enumerate(PL.strokes(P, ln['t']))]
            g.append(dict(name=name, kind='line', P0=ln['p0'], P1=ln['p1'], axis=ax, target=(ln['p0'], ln['p1']),
                          line=name))
            g += [dict(name=f'{name}.end/{k}', cross=f'{name}.end', kind='stroke', P0=a, P1=b, axis=ax, target=(a, b),
                       line=name) for k, (a, b) in enumerate(PL.strokes(c1, ln['t']))]
            groups.append((name, g))
        if sheet == 'V':
            for c in PL.crosses('V'):
                if c['line'] is None:
                    groups.append((c['name'], [dict(name=f'{c["name"]}/{k}', cross=c['name'], kind='stroke', P0=a,
                                                    P1=b, axis=VERT.copy(), target=(a, b), line=None)
                                               for k, (a, b) in enumerate(PL.strokes(c['P'], c['t']))]))
    else:
        for cp in PL.lines(sheet, copy=True):
            base = lns[cp['base']]
            P0, P1 = (commands or {}).get(cp['name'], (cp['p0'], cp['p1']))
            groups.append((cp['name'], [dict(name=cp['name'], kind='line', P0=np.asarray(P0, float),
                                             P1=np.asarray(P1, float), axis=axis_for(sheet, base),
                                             target=(cp['p0'], cp['p1']), line=cp['base'])]))
        for cn in PL.DRIFT[sheet]:
            c = PL.cross_by_name(sheet, cn)
            ax = axis_for(sheet, lns.get(c['line']))
            groups.append((f'{cn}.x', [dict(name=f'{cn}.x/{k}', cross=f'{cn}.x', kind='stroke', P0=a, P1=b, axis=ax,
                                            target=(a, b), line=c['line'])
                                       for k, (a, b) in enumerate(PL.strokes(c['P'], c['t'], 'x'))]))
    return groups


# ------------------------------------------------------------------------------------------------ planning
def min_jerk(q0, q1, T, dt=0.01):
    n = max(1, int(round(T / dt)))
    s = np.arange(1, n + 1) / n
    r = 10 * s ** 3 - 15 * s ** 4 + 6 * s ** 5
    return [q0 + (q1 - q0) * x for x in r]


def move_time(q0, q1, omega=OMEGA_AIR):
    return max(0.5, 1.875 * float(np.abs(np.asarray(q1)[:N_ARM] - np.asarray(q0)[:N_ARM]).max()) / omega)


def plan_stroke(pk, it, hint=None):
    """Joint samples for one stroke or line (warm-started from hint, else every IK branch), with the lifted poses
    before and after it. Returns dict(Q, q_in, q_out, lift) or dict(error=...)."""
    P0, P1, ax = it['P0'], it['P1'], it['axis']
    n = max(2, int(round(np.linalg.norm(P1 - P0) / STEP)))
    marks = [P0 + (P1 - P0) * i / n for i in range(n + 1)]
    tips = [tip_for(P, ax, pk.depth_at(P)) for P in marks]
    why = 'no IK solution at the start'
    starts = [hint] if hint is not None else []
    for q0 in starts + pk.branches(tips[0], ax, hint=starts or None):
        if pk.clearance(q0) < CLEAR:
            continue
        Q, why = pk.follow(tips, ax, q0)
        if why is not None:
            continue
        for L in LIFT:
            Qi = pk.line_ik(tips[0], tips[0] - L * ax, ax, Q[0], 4)
            Qo = pk.line_ik(tips[-1], tips[-1] - L * ax, ax, Q[-1], 4)
            if Qi is None or Qo is None:
                continue
            if min(pk.clearance(q) for q in Qi + Qo) < CLEAR:
                continue
            if min(pk.free_tip_z(Qi[-1]), pk.free_tip_z(Qo[-1])) < 0.002:
                continue
            return dict(Q=np.array(Q), q_in=Qi[-1], q_out=Qo[-1], lift=L, marks=np.array(marks))
        why = 'no room to lift the pen off'
    return dict(error=why)


def _air_ok(pk, qa, qb, n=16):
    for s in np.linspace(0, 1, n):
        q = qa + (qb - qa) * s
        if pk.clearance(q) < CLEAR or pk.free_tip_z(q) < 0.002:
            return False
    return True


# Fixed poses (model radians, the five arm joints), side +1; side -1 turns the wrist roll half a turn.
#   tool: the hand raised in front of the base, gripper about 27 deg from pointing down, the jaws closing along the
#         robot's y; the holder goes in from below with its sleeve pointing forward, toward someone in front
#   park: the hand raised to the robot's left, beside the sheet's near-left corner, out of a photo from above
Q_TOOL_DEG = (3.0, -28.0, 6.0, 85.0, -88.0)
Q_PARK_DEG = (-81.0, -17.0, -4.0, 85.0, -84.0)
JAW_OPEN_GAP = 0.030     # jaws this far open to put the holder in or take it out


def fixed_pose(name, side=1):
    q = np.radians(Q_TOOL_DEG if name == 'tool' else Q_PARK_DEG)
    if side < 0:
        q[4] = q[4] + np.pi
    return q


def hover_pose(pk, xy=(0.22, 0.0), z=0.09, hint=None):
    sols = pk.branches(np.r_[xy, z], VERT, hint=hint)
    return sols[0] if sols else None


def plan_round(pk, sheet, rnd, q_start, q_end=None, commands=None):
    """The whole round as 100 Hz joint samples (5 arm joints) from q_start through every group to q_end (default:
    back to q_start). Returns dict(Q, labels, segments=[(name, i0, i1)], items=[...], hover, errors)."""
    q_start = np.asarray(q_start, float)[:N_ARM]
    q_end = q_start if q_end is None else np.asarray(q_end, float)[:N_ARM]
    hover = hover_pose(pk, hint=[q_start])
    groups = round_items(sheet, rnd, commands)
    planned, errors = [], []
    q_hint = None
    # nearest group first, from where the pen is (warm start along the way)
    left = list(groups)
    here = pk.mark(q_start)
    while left:
        k = int(np.argmin([np.linalg.norm(g[1][0]['P0'] - here) for g in left]))
        gname, items = left.pop(k)
        for it in items:
            p = plan_stroke(pk, it, hint=q_hint)
            if 'error' in p and q_hint is not None:
                p = plan_stroke(pk, it)
            if 'error' in p:
                errors.append((it['name'], p['error']))
                continue
            it.update(p)
            planned.append(it)
            q_hint = p['Q'][-1]
            here = it['P1']
    Q, labels, segs = [], [], []

    def put(qs, lab):
        for x in qs:
            Q.append(np.asarray(x, float))
            labels.append(lab)

    q = q_start
    Q.append(q.copy())
    labels.append(('start', -1))
    for k, it in enumerate(planned):
        i0 = len(Q) - 1
        if _air_ok(pk, q, it['q_in']):
            put(min_jerk(q, it['q_in'], move_time(q, it['q_in'])), ('air', k))
        elif hover is not None:
            put(min_jerk(q, hover, move_time(q, hover)), ('air', k))
            put(min_jerk(hover, it['q_in'], move_time(hover, it['q_in'])), ('air', k))
        else:
            errors.append((it['name'], 'no clear way there in the air'))
            put(min_jerk(q, it['q_in'], move_time(q, it['q_in'])), ('air', k))
        put(min_jerk(it['q_in'], it['Q'][0], T_APPROACH), ('down', k))
        put([it['Q'][0]] * int(T_SETTLE / 0.01), ('settle', k))
        per = int(round(STEP / PEN_SPEED / 0.01))
        Qd = it['Q']
        for i in range(len(Qd) - 1):
            for j in range(1, per + 1):
                put([Qd[i] + (Qd[i + 1] - Qd[i]) * j / per], ('draw', k, i + j / per))
        put(min_jerk(Qd[-1], it['q_out'], T_APPROACH), ('up', k))
        q = it['q_out']
        segs.append((it['name'], i0, len(Q) - 1))
    i0 = len(Q) - 1
    if _air_ok(pk, q, q_end):
        put(min_jerk(q, q_end, move_time(q, q_end)), ('air', -1))
    elif hover is not None:
        put(min_jerk(q, hover, move_time(q, hover)), ('air', -1))
        put(min_jerk(hover, q_end, move_time(hover, q_end)), ('air', -1))
    else:
        errors.append(('end', 'no clear way back in the air'))
        put(min_jerk(q, q_end, move_time(q, q_end)), ('air', -1))
    segs.append(('back', i0, len(Q) - 1))
    return dict(Q=np.array(Q), labels=labels, segments=segs, items=planned, hover=hover, errors=errors,
                sheet=sheet, round=rnd)


def check_plan(pk, plan, every=5):
    """Clearances, limits and speeds over the whole plan. The table check skips the samples where the pen touches."""
    Q, lab = plan['Q'], plan['labels']
    touch = {'down', 'settle', 'draw', 'up'}
    cl = [pk.clearance(Q[i]) for i in range(0, len(Q), every)]
    sc = [pk.self_clearance(Q[i]) for i in range(0, len(Q), every * 4)]
    air_tip = [pk.free_tip_z(Q[i]) for i in range(0, len(Q), every) if lab[i][0] == 'air']
    v = np.abs(np.diff(Q, axis=0)).max(0) / 0.01
    margin = np.degrees(np.minimum(Q - pk.lo, pk.hi - Q).min(0))
    return dict(min_clear_mm=round(1000 * min(cl), 1), min_self_clear_mm=round(1000 * min(sc), 1),
                min_air_tip_mm=round(1000 * min(air_tip), 1) if air_tip else None,
                max_joint_speed_deg_s=np.degrees(v).round(1).tolist(),
                min_limit_margin_deg=margin.round(1).tolist(),
                duration_s=round(len(Q) * 0.01, 1), n_items=len(plan['items']), errors=plan['errors'],
                touching_s=round(sum(1 for x in lab if x[0] in touch) * 0.01, 1))
