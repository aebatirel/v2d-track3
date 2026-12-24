"""Bridge: build a toy bridge from two pillars and a plank (milestone 5, sealed task 2, near; written for the study,
not learned from a video: SKILL is empty).

Set-up: two identical wooden pillars (square blocks standing on end) stand on the table, too far apart for the
plank to reach across. A plank (a long flat block) lies flat on the table. The task: stand the pillars at a
suitable distance from each other and lay the plank across their tops, so that it rests on both pillars with a
clear gap of at least 4 cm between them (room for a toy car to pass under).

Design choices (labelled): pillars 2.6-3.0 cm square, 3.5-4.5 cm tall (both the same), 20-50 g; plank 12-14 cm
long, 2.4-3.0 cm wide, 1.0-1.4 cm thick, 15-40 g; friction 0.5-0.9. The pillars stand 12-22 cm from the base axis
(azimuth -60 to +40 deg), their centres at least the plank's length + 2 cm apart (at most 25 cm); the plank's
centre 13-21 cm from the base axis, its outline at least 3 cm from each pillar. The fixed RGB-D camera of the other
tasks, with their calibration error. Only finish() reads the simulator's object state, after the program has
returned (and the arm has held still for 1 s).
"""
from dataclasses import dataclass, field

import mujoco
import numpy as np

from .scene import add_cameras, base_spec
from .tasks_common import true_camera

FAILURES = ('perception', 'unreachable', 'grasp_miss', 'toppled', 'not_placed', 'dropped', 'not_spanning',
            'gap_too_small', 'time_limit')
METRICS = ('on_both', 'gap_mm', 'plank_tilt_deg', 'max_pillar_tilt_deg', 'sim_time_s')
SETTLE = 0.3
SKILL = {}
ROI = (0.04, 0.40, -0.30, 0.22)
GAP_MIN = 0.040                   # clear gap between the pillars, along the plank (m)
REST_TOL = 0.004                  # the plank rests on a pillar: its underside within this of the pillar's top (m)
TILT_MAX = 8.0                    # pillars upright and the plank level within this (deg)
STAND_S = 1.0
COLOURS = ((0.80, 0.30, 0.25, 1), (0.25, 0.55, 0.80, 1), (0.95, 0.80, 0.25, 1), (0.35, 0.70, 0.40, 1),
           (0.85, 0.55, 0.20, 1), (0.60, 0.40, 0.75, 1))


@dataclass
class BridgeScene:
    w: float = 0.028              # pillar side
    hp: float = 0.04              # pillar height
    pillar_mass: tuple = (0.03, 0.03)
    pillar_xy: tuple = ((0.15, -0.10), (0.17, 0.08))
    pillar_yaw: tuple = (0.0, 0.0)
    L: float = 0.13               # plank length
    b: float = 0.027              # plank width
    t: float = 0.012              # plank thickness
    plank_mass: float = 0.025
    plank_xy: tuple = (0.20, -0.02)
    plank_yaw: float = 0.0        # azimuth of the plank's long axis
    friction: float = 0.7
    pillar_rgba: tuple = COLOURS[0]
    plank_rgba: tuple = COLOURS[1]
    cam_pos: tuple = (0.20, -0.30, 0.52)
    cam_target: tuple = (0.19, -0.03, 0.0)

    def plank_corners(self, xy=None, yaw=None):
        xy = np.asarray(self.plank_xy if xy is None else xy)
        yaw = self.plank_yaw if yaw is None else yaw
        u, v = np.array([np.cos(yaw), np.sin(yaw)]), np.array([-np.sin(yaw), np.cos(yaw)])
        return np.array([xy + u * a + v * c for a in (-self.L / 2, self.L / 2) for c in (-self.b / 2, self.b / 2)])


def _in_roi(p, m):
    return ROI[0] + m < p[0] < ROI[1] - m and ROI[2] + m < p[1] < ROI[3] - m


def sample_scene(rng, cal_err=None):
    cp, ct = true_camera(rng, cal_err)
    cols = rng.permutation(len(COLOURS))[:2]
    for _ in range(5000):
        L = rng.uniform(0.12, 0.14)
        pxy = []
        for _i in range(2):
            r, a = rng.uniform(0.12, 0.22), np.radians(rng.uniform(-60, 40))
            pxy.append(r * np.array([np.cos(a), np.sin(a)]))
        sep = np.linalg.norm(pxy[0] - pxy[1])
        if not (L + 0.02 < sep < 0.25) or not all(_in_roi(p, 0.04) for p in pxy):
            continue
        rk, ak = rng.uniform(0.13, 0.21), np.radians(rng.uniform(-60, 40))
        s = BridgeScene(w=rng.uniform(0.026, 0.030), hp=rng.uniform(0.035, 0.045),
                        pillar_mass=tuple(float(x) for x in rng.uniform(0.02, 0.05, 2)),
                        pillar_xy=tuple(tuple(float(c) for c in p) for p in pxy),
                        pillar_yaw=tuple(float(x) for x in rng.uniform(0, np.pi / 2, 2)),
                        L=L, b=rng.uniform(0.024, 0.030), t=rng.uniform(0.010, 0.014),
                        plank_mass=rng.uniform(0.015, 0.04), plank_xy=tuple(rk * np.array([np.cos(ak), np.sin(ak)])),
                        plank_yaw=float(rng.uniform(0, np.pi)), friction=rng.uniform(0.5, 0.9),
                        pillar_rgba=COLOURS[cols[0]], plank_rgba=COLOURS[cols[1]], cam_pos=cp, cam_target=ct)
        c = s.plank_corners()
        if not all(_in_roi(p, 0.015) for p in c):
            continue
        # the plank's outline at least 3 cm from each pillar (pillar as a disc of its half diagonal)
        ok = True
        yaw = s.plank_yaw
        u, v = np.array([np.cos(yaw), np.sin(yaw)]), np.array([-np.sin(yaw), np.cos(yaw)])
        for p in pxy:
            rel = p - np.asarray(s.plank_xy)
            du, dv = max(abs(rel @ u) - L / 2, 0.0), max(abs(rel @ v) - s.b / 2, 0.0)
            if np.hypot(du, dv) < 0.03 + s.w / np.sqrt(2):
                ok = False
        if ok:
            return s
    raise RuntimeError('no scene')


def build(s: BridgeScene):
    spec = base_spec(center=(0.17, -0.02, 0.04))
    spec.option.noslip_iterations = 5          # as sim/rack.py: no creep of a part pinched in the jaws
    wb = spec.worldbody
    kw = dict(group=1, condim=4, friction=[s.friction, 0.005, 0.0001], solref=[0.004, 1],
              solimp=[0.95, 0.99, 0.001, 0.5, 2])
    for i in range(2):
        x, y = s.pillar_xy[i]
        yaw, m = s.pillar_yaw[i], s.pillar_mass[i]
        b = wb.add_body(name=f'pillar{i}', pos=[x, y, 0.0002], quat=[np.cos(yaw / 2), 0, 0, np.sin(yaw / 2)])
        b.add_freejoint(name=f'pillar{i}')
        b.explicitinertial = True
        b.mass = m
        b.ipos = [0, 0, s.hp / 2]
        b.inertia = [m * (s.w ** 2 + s.hp ** 2) / 12] * 2 + [m * s.w ** 2 / 6]
        b.add_geom(name=f'pillar{i}', type=mujoco.mjtGeom.mjGEOM_BOX, size=[s.w / 2, s.w / 2, s.hp / 2],
                   pos=[0, 0, s.hp / 2], rgba=list(s.pillar_rgba), **kw)
    p = wb.add_body(name='plank', pos=[s.plank_xy[0], s.plank_xy[1], 0.0002],
                    quat=[np.cos(s.plank_yaw / 2), 0, 0, np.sin(s.plank_yaw / 2)])
    p.add_freejoint(name='plank')
    p.explicitinertial = True
    m = s.plank_mass
    p.mass = m
    p.ipos = [0, 0, s.t / 2]
    p.inertia = [m * (s.b ** 2 + s.t ** 2) / 12, m * (s.L ** 2 + s.t ** 2) / 12, m * (s.L ** 2 + s.b ** 2) / 12]
    p.add_geom(name='plank', type=mujoco.mjtGeom.mjGEOM_BOX, size=[s.L / 2, s.b / 2, s.t / 2], pos=[0, 0, s.t / 2],
               rgba=list(s.plank_rgba), **kw)
    add_cameras(spec, s.cam_pos, s.cam_target, 55.0, view_pos=(0.50, -0.42, 0.32), view_target=(0.17, -0.03, 0.03))
    return spec.compile()


# ---------------------------------------------------------------- scoring (simulator state, after the program)
def tilt_of(R, symmetric=True):
    z = abs(R[2, 2]) if symmetric else R[2, 2]
    return float(np.degrees(np.arccos(np.clip(z, -1, 1))))


def finish(rb, d, truth, s, log, result, recorder):
    """Success: both pillars stand upright (within 8 deg; upside down counts as upright), the plank rests on both
    (each pillar's top centre under the plank's outline, the plank's underside within 4 mm of each pillar's top),
    level within 8 deg, and the clear gap between the pillars along the plank is at least 4 cm, 1 s after the
    program returned. Failure labels: a label the program returned is kept; else toppled (a pillar more than 8 deg
    from upright), not_placed (the plank lies where it lay, within 2 cm), dropped (it lies flat on the table
    elsewhere), not_spanning (anything else: on one pillar, leaning, between them...), gap_too_small (it rests on
    both but the gap is under 4 cm)."""
    result['sim_time_s'] = round(rb.t, 2)
    rb.hold(STAND_S)
    pk, Rk = truth('plank')
    ax = Rk[:, 0]
    u = ax[:2] / max(np.linalg.norm(ax[:2]), 1e-9)
    plank_tilt = tilt_of(Rk)
    bottom = pk[2] if Rk[2, 2] > 0 else pk[2] - s.t        # the plank's underside (it may lie upside down)
    under, tilts, us, ext = [], [], [], []
    for i in range(2):
        pp, Rp = truth(f'pillar{i}')
        tilts.append(tilt_of(Rp))
        top = pp + Rp[:, 2] * s.hp
        top = top if top[2] >= pp[2] else pp                # the centre of its upper square face
        loc = Rk.T @ (top - pk)
        under.append(abs(loc[0]) < s.L / 2 and abs(loc[1]) < s.b / 2 and abs(bottom - top[2]) < REST_TOL)
        us.append(float((top[:2] - pk[:2]) @ u))
        phi = np.arctan2(Rp[1, 0], Rp[0, 0]) - np.arctan2(u[1], u[0])
        ext.append(s.w / 2 * (abs(np.cos(phi)) + abs(np.sin(phi))))
    gap = abs(us[0] - us[1]) - ext[0] - ext[1]
    on_both = all(under) and plank_tilt < TILT_MAX
    result.update(on_both=bool(on_both), gap_mm=round(float(gap) * 1000, 1), plank_tilt_deg=round(plank_tilt, 1),
                  max_pillar_tilt_deg=round(max(tilts), 1), plank_final=np.round(pk, 4).tolist())
    if result['failure'] is None:
        flat_on_table = bottom < 0.003 and plank_tilt < TILT_MAX
        if max(tilts) > TILT_MAX:
            result['failure'] = 'toppled'
        elif on_both and gap >= GAP_MIN:
            result['success'] = True
        elif on_both:
            result['failure'] = 'gap_too_small'
        elif flat_on_table and np.linalg.norm(pk[:2] - np.asarray(s.plank_xy)) < 0.02:
            result['failure'] = 'not_placed'
        elif flat_on_table:
            result['failure'] = 'dropped'
        else:
            result['failure'] = 'not_spanning'
    result['log'] = log
    if recorder:
        recorder.end(result)
    return result
