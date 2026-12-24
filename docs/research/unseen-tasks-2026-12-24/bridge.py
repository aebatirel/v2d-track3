"""Bridge: build a toy bridge from two pillars and a plank.

Set-up: two equal square pillars stand on the table, too far apart for the plank to reach across; the plank lies
flat on the table. The task: move the pillars (one is enough) so that they stand apart with a passage of at least
45 mm between them, and lay the plank on top of both, so that it covers both pillars' tops and runs over their
middles.

Design choices: pillars 28-33 mm square, 38-48 mm tall, 30-70 g; plank 132-145 mm long, 25-30 mm wide, 20-24 mm
thick, 30-70 g; friction 0.4-0.9; the pillars start with at least the plank's length + 5 mm between their centres.
Pillars 13-21 cm and the plank's middle 13-20 cm from the arm's base axis. The fixed RGB-D camera of the other
tasks, with their calibration error. Only finish() reads the simulator's object state.
"""
from dataclasses import dataclass

import mujoco
import numpy as np

from .scene import add_cameras, base_spec
from .tasks_common import true_camera

FAILURES = ('perception', 'unreachable', 'grasp_miss', 'dropped', 'toppled', 'not_spanning', 'passage_narrow',
            'off_line', 'not_covering', 'time_limit')
METRICS = ('n_supports', 'passage_mm', 'off_line_mm', 'cover_mm', 'plank_tilt_deg', 'sim_time_s')
SETTLE = 0.3
SKILL = {}
ROI = (0.04, 0.40, -0.30, 0.22)
PASSAGE = 0.045                   # free width between the pillars (m)
STAND_S = 1.0                     # s the arm holds still after the program before scoring
REST_TOL = 0.003                  # the plank's underside within this of a pillar's top (m)
TILT_MAX_DEG = 5.0
LINE_TOL = 0.010                  # a pillar's middle within this of the plank's centre line (m)
COVER_TOL = 0.002                 # a pillar's top may stick out past the plank's end by this (m)


@dataclass
class BridgeScene:
    w: float = 0.030              # pillar side
    h: float = 0.043              # pillar height
    plank: tuple = (0.138, 0.028, 0.022)   # length, width, thickness
    pillar_xy: tuple = ((0.15, 0.08), (0.15, -0.12))
    pillar_yaw: tuple = (0.0, 0.0)
    plank_xy: tuple = (0.18, -0.02)
    plank_yaw: float = 0.0
    pillar_mass: tuple = (0.05, 0.05)
    plank_mass: float = 0.05
    friction: float = 0.6
    pillar_rgba: tuple = (0.85, 0.3, 0.25, 1)
    plank_rgba: tuple = (0.85, 0.7, 0.45, 1)
    cam_pos: tuple = (0.20, -0.30, 0.52)
    cam_target: tuple = (0.19, -0.03, 0.0)


def sample_scene(rng, cal_err=None):
    cp, ct = true_camera(rng, cal_err)
    pal = [(0.85, 0.3, 0.25, 1), (0.25, 0.5, 0.85, 1), (0.35, 0.65, 0.35, 1), (0.85, 0.7, 0.45, 1)]
    k = rng.permutation(len(pal))
    s = BridgeScene(w=rng.uniform(0.028, 0.033), h=rng.uniform(0.038, 0.048),
                    plank=(rng.uniform(0.132, 0.145), rng.uniform(0.025, 0.030), rng.uniform(0.020, 0.024)),
                    pillar_mass=tuple(rng.uniform(0.03, 0.07, 2)), plank_mass=rng.uniform(0.03, 0.07),
                    friction=rng.uniform(0.4, 0.9), pillar_rgba=pal[k[0]], plank_rgba=pal[k[1]], cam_pos=cp,
                    cam_target=ct)
    L, W, _ = s.plank

    def polar(r0, r1):
        r, a = rng.uniform(r0, r1), np.radians(rng.uniform(-60, 40))
        return np.array([r * np.cos(a), r * np.sin(a)])
    for _ in range(20000):
        p = [polar(0.13, 0.21), polar(0.13, 0.21)]
        if np.linalg.norm(p[0] - p[1]) < L + 0.005:
            continue
        c, yaw = polar(0.13, 0.20), rng.uniform(0, np.pi)
        u = np.array([np.cos(yaw), np.sin(yaw)])
        ends = np.array([c - u * L / 2, c + u * L / 2])
        if np.linalg.norm(ends, axis=1).min() < 0.09 or ends[:, 0].min() < ROI[0] + 0.03 or \
                ends[:, 0].max() > ROI[1] - 0.03 or ends[:, 1].min() < ROI[2] + 0.03 or ends[:, 1].max() > ROI[3] - 0.03:
            continue
        dist = [np.linalg.norm(q - (c + u * np.clip((q - c) @ u, -L / 2, L / 2))) for q in p]
        if min(dist) < W / 2 + s.w / np.sqrt(2) + 0.055:       # room for the jaws
            continue
        s.pillar_xy, s.plank_xy, s.plank_yaw = tuple(map(tuple, p)), tuple(c), float(yaw)
        s.pillar_yaw = tuple(rng.uniform(0, np.pi / 2, 2))
        return s
    raise RuntimeError('no scene')


def _block(wb, name, size, xy, yaw, mass, friction, rgba):
    a, b, c = size
    o = wb.add_body(name=name, pos=[xy[0], xy[1], c / 2 + 0.0002], quat=[np.cos(yaw / 2), 0, 0, np.sin(yaw / 2)])
    o.add_freejoint(name=name)
    o.explicitinertial = True
    o.mass, o.ipos = mass, [0, 0, 0]
    o.inertia = [mass * (b * b + c * c) / 12, mass * (a * a + c * c) / 12, mass * (a * a + b * b) / 12]
    o.add_geom(name=name, type=mujoco.mjtGeom.mjGEOM_BOX, size=[a / 2, b / 2, c / 2], rgba=list(rgba), group=1,
               condim=4, friction=[friction, 0.005, 0.0001], solref=[0.004, 1], solimp=[0.95, 0.99, 0.001, 0.5, 2])


def build(s: BridgeScene):
    spec = base_spec(center=(0.17, -0.03, 0.04))
    spec.option.noslip_iterations = 5          # as the kit's rack: no creep of a part pinched in the jaws
    wb = spec.worldbody
    for i in range(2):
        _block(wb, f'pillar{i}', (s.w, s.w, s.h), s.pillar_xy[i], s.pillar_yaw[i], s.pillar_mass[i], s.friction,
               s.pillar_rgba)
    _block(wb, 'plank', s.plank, s.plank_xy, s.plank_yaw, s.plank_mass, s.friction, s.plank_rgba)
    add_cameras(spec, s.cam_pos, s.cam_target, 55.0, view_pos=(0.50, -0.42, 0.32), view_target=(0.17, -0.03, 0.03))
    return spec.compile()


def finish(rb, d, truth, s, log, result, recorder):
    """Success, STAND_S s after the program returned: both pillars upright (5 deg) on the table; the plank level
    (5 deg), its underside on both pillars' tops (3 mm); each pillar's middle within 10 mm of the plank's centre
    line; neither pillar's top sticks out past the plank's end by more than 2 mm; at least 45 mm free between the
    pillars. Labels: a label the program returned is kept; else toppled, not_spanning, off_line, not_covering,
    passage_narrow."""
    result['sim_time_s'] = round(rb.t, 2)
    rb.hold(STAND_S)
    L, W, T = s.plank
    pp, Rp = truth('plank')
    u = Rp[:2, 0] / np.linalg.norm(Rp[:2, 0])
    n = np.array([-u[1], u[0]])
    deg = lambda c: float(np.degrees(np.arccos(np.clip(abs(c), 0, 1))))
    tilt = deg(Rp[2, 2])
    upright, on, lines, spans = [], [], [], []
    for i in range(2):
        P, R = truth(f'pillar{i}')
        upright.append(deg(R[2, 2]) < TILT_MAX_DEG and abs(P[2] - s.h / 2) < 0.003)
        rel = P[:2] - pp[:2]
        a = float(rel @ u)
        half = s.w / 2 * (abs(R[:2, 0] @ u) + abs(R[:2, 1] @ u))    # the pillar's half extent along the plank
        under = pp[2] + (a * Rp[2, 0] / np.linalg.norm(Rp[:2, 0])) - T / 2
        on.append(abs(under - s.h) < REST_TOL and abs(a) < L / 2 and abs(rel @ n) < W / 2)
        lines.append(abs(float(rel @ n)))
        spans.append((a - half, a + half))
    spans.sort()
    passage = spans[1][0] - spans[0][1]
    cover = L / 2 - max(-spans[0][0], spans[1][1])
    result.update(n_supports=sum(on), passage_mm=round(passage * 1000, 1), off_line_mm=round(max(lines) * 1000, 1),
                  cover_mm=round(cover * 1000, 1), plank_tilt_deg=round(tilt, 1))
    if result['failure'] is None:
        if not all(upright):
            result['failure'] = 'toppled'
        elif not all(on) or tilt > TILT_MAX_DEG:
            result['failure'] = 'not_spanning'
        elif max(lines) > LINE_TOL:
            result['failure'] = 'off_line'
        elif cover < -COVER_TOL:
            result['failure'] = 'not_covering'
        elif passage < PASSAGE:
            result['failure'] = 'passage_narrow'
        else:
            result['success'] = True
    result['log'] = log
    if recorder:
        recorder.end(result)
    return result
