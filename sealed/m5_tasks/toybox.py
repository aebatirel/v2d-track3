"""Toy box: take the square lid off a toy box by its knob, put the toy block lying on the table into the box, and
put the lid back on (milestone 5, sealed task 1, near; written for the study, not learned from a video: SKILL is
empty).

Set-up: a square box with a square lid stands on the table, turned by a random angle about the vertical. The lid
rests on the box's rim; under its plate a square skirt (a flange) hangs into the box's opening with 2 mm of play on
each side, so the lid seats only when it is turned to line up with the box (within about 4 deg, modulo 90 deg).
The skirt's walls lean inward by 20 deg (a 2.5 mm lead-in). A round knob sits in the middle of the lid. A toy
block (a cube) lies on the table nearby. The task: lid off, block in, lid back on.

Design choices (labelled): box 7.2-8.2 cm square, 4.0-4.8 cm tall, walls and floor 4 mm, 0.3-0.6 kg, a free body
(it can be pushed or dragged); lid plate 4 mm thick, 3 mm overhang, skirt 7 mm deep and 2 mm thick, 40-90 g; knob
9-12 mm in radius, 16-20 mm tall; block 2.2-2.7 cm, 10-30 g, at most as tall as the room under the skirt minus
3 mm. The box's centre 16-20 cm from the base axis (azimuth -35 to +5 deg); the block 12-21 cm (azimuth -60 to +40
deg), its centre at least 4 cm + half its diagonal from the box's outline. The fixed RGB-D camera of the other
tasks, with their calibration error. Only finish() reads the simulator's object state, after the program has
returned.
"""
from dataclasses import dataclass

import mujoco
import numpy as np

from .scene import add_cameras, base_spec
from .tasks_common import true_camera

FAILURES = ('perception', 'unreachable', 'grasp_miss', 'box_moved', 'not_placed', 'dropped', 'not_inside',
            'not_covered', 'time_limit')
METRICS = ('toy_in', 'lid_dz_mm', 'lid_tilt_deg', 'lid_yaw_err_deg', 'box_shift_mm', 'sim_time_s')
SETTLE = 0.3
SKILL = {}
ROI = (0.04, 0.40, -0.30, 0.22)
WALL = 0.004                      # box walls and floor
LID_T = 0.004                     # lid plate
OVERHANG = 0.003                  # lid plate beyond the box's outer faces
SKIRT_H, SKIRT_T = 0.007, 0.002   # skirt depth and thickness
SKIRT_CLEAR = 0.002               # skirt (its top edge) to the box's inner faces, per side
SKIRT_TAPER = np.radians(20)      # the skirt's walls lean inward going down
SEAT_TOL = 0.0025                 # seated: the lid plate's underside within this of the rim (m)
TILT_MAX = 3.0                    # ... and level within this (deg)
MOVED_TOL, TURNED_TOL = 0.015, 8.0  # the box moved: more than this (m) or turned more (deg)
STAND_S = 0.5


@dataclass
class ToyboxScene:
    B: float = 0.076              # box outer side
    Hb: float = 0.044             # box height (rim top)
    box_xy: tuple = (0.18, -0.05)
    box_yaw: float = 0.3
    box_mass: float = 0.45
    lid_off: tuple = (0.0, 0.0)   # lid centre offset from the box's axis at the start (within the play)
    lid_mass: float = 0.06
    knob_r: float = 0.010
    knob_h: float = 0.018
    toy: float = 0.025            # cube edge
    toy_mass: float = 0.02
    toy_xy: tuple = (0.15, 0.10)
    toy_yaw: float = 0.0
    friction: float = 0.7         # toy and lid friction
    box_rgba: tuple = (0.85, 0.35, 0.30, 1)
    lid_rgba: tuple = (0.95, 0.80, 0.30, 1)
    toy_rgba: tuple = (0.25, 0.55, 0.85, 1)
    cam_pos: tuple = (0.20, -0.30, 0.52)
    cam_target: tuple = (0.19, -0.03, 0.0)

    def inner_half(self):
        return self.B / 2 - WALL

    def skirt_half(self):
        """Half side of the skirt's outline at its top edge."""
        return self.inner_half() - SKIRT_CLEAR

    def corners(self):
        c, s = np.cos(self.box_yaw), np.sin(self.box_yaw)
        R = np.array([[c, -s], [s, c]])
        h = self.B / 2 + OVERHANG
        return np.array([np.asarray(self.box_xy) + R @ np.array([a, b]) for a in (-h, h) for b in (-h, h)])


def sample_scene(rng, cal_err=None):
    cp, ct = true_camera(rng, cal_err)
    boxes = [(0.85, 0.35, 0.30, 1), (0.30, 0.60, 0.45, 1), (0.35, 0.45, 0.80, 1), (0.80, 0.75, 0.65, 1)]
    lids = [(0.95, 0.80, 0.30, 1), (0.92, 0.92, 0.90, 1), (0.60, 0.35, 0.70, 1), (0.20, 0.20, 0.22, 1)]
    toys = [(0.25, 0.55, 0.85, 1), (0.95, 0.45, 0.15, 1), (0.30, 0.75, 0.35, 1), (0.85, 0.20, 0.55, 1)]
    for _ in range(2000):
        rb_, ab = rng.uniform(0.16, 0.20), np.radians(rng.uniform(-35, 5))
        B, Hb = rng.uniform(0.072, 0.082), rng.uniform(0.040, 0.048)
        toy = rng.uniform(0.022, 0.027)
        if toy > Hb - WALL - SKIRT_H - 0.003:
            continue
        ang = rng.uniform(0, 2 * np.pi)
        s = ToyboxScene(B=B, Hb=Hb, box_xy=tuple(rb_ * np.array([np.cos(ab), np.sin(ab)])),
                        box_yaw=float(rng.uniform(0, np.pi / 2)), box_mass=rng.uniform(0.3, 0.6),
                        lid_off=tuple(rng.uniform(0, 0.0015) * np.array([np.cos(ang), np.sin(ang)])),
                        lid_mass=rng.uniform(0.04, 0.09), knob_r=rng.uniform(0.009, 0.012),
                        knob_h=rng.uniform(0.016, 0.020), toy=toy, toy_mass=rng.uniform(0.01, 0.03),
                        toy_yaw=float(rng.uniform(0, np.pi / 2)), friction=rng.uniform(0.5, 0.9),
                        box_rgba=boxes[int(rng.integers(4))], lid_rgba=lids[int(rng.integers(4))],
                        toy_rgba=toys[int(rng.integers(4))], cam_pos=cp, cam_target=ct)
        c = s.corners()
        if not (c[:, 0].min() > ROI[0] + 0.02 and c[:, 0].max() < ROI[1] - 0.01
                and c[:, 1].min() > ROI[2] + 0.01 and c[:, 1].max() < ROI[3] - 0.01):
            continue
        rt, at = rng.uniform(0.12, 0.21), np.radians(rng.uniform(-60, 40))
        txy = rt * np.array([np.cos(at), np.sin(at)])
        cb, sb = np.cos(s.box_yaw), np.sin(s.box_yaw)
        rel = np.array([[cb, sb], [-sb, cb]]) @ (txy - np.asarray(s.box_xy))
        dout = np.hypot(*np.maximum(np.abs(rel) - (s.B / 2 + OVERHANG), 0.0))
        if dout < 0.04 + toy / np.sqrt(2):
            continue
        if not (ROI[0] + 0.05 < txy[0] < ROI[1] - 0.05 and ROI[2] + 0.05 < txy[1] < ROI[3] - 0.05):
            continue
        s.toy_xy = tuple(txy)
        return s
    raise RuntimeError('no scene')


def knob_rgba(s):
    """Dark grey; light grey on a dark lid."""
    return [0.75, 0.75, 0.78, 1] if max(s.lid_rgba[:3]) < 0.3 else [0.2, 0.2, 0.22, 1]


def _box(body, name, lo, hi, rgba, **kw):
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    body.add_geom(name=name, type=mujoco.mjtGeom.mjGEOM_BOX, size=((hi - lo) / 2).tolist(),
                  pos=((hi + lo) / 2).tolist(), rgba=list(rgba), group=1, condim=4, **kw)


def build(s: ToyboxScene):
    spec = base_spec(center=(0.17, -0.02, 0.04))
    spec.option.noslip_iterations = 5          # as sim/rack.py: no creep of a part pinched in the jaws
    wb = spec.worldbody
    B, Hb, hi = s.B, s.Hb, s.inner_half()
    fr = dict(friction=[0.6, 0.005, 0.0001])
    box = wb.add_body(name='box', pos=[s.box_xy[0], s.box_xy[1], 0.0],
                      quat=[np.cos(s.box_yaw / 2), 0, 0, np.sin(s.box_yaw / 2)])
    box.add_freejoint(name='box')
    box.explicitinertial = True
    box.mass = s.box_mass
    box.ipos = [0, 0, Hb * 0.35]
    box.inertia = [s.box_mass * (B ** 2 + Hb ** 2) / 12] * 2 + [s.box_mass * B ** 2 / 6]
    _box(box, 'box_floor', (-B / 2, -B / 2, 0), (B / 2, B / 2, WALL), s.box_rgba, **fr)
    _box(box, 'box_wall0', (hi, -B / 2, WALL), (B / 2, B / 2, Hb), s.box_rgba, **fr)
    _box(box, 'box_wall1', (-B / 2, -B / 2, WALL), (-hi, B / 2, Hb), s.box_rgba, **fr)
    _box(box, 'box_wall2', (-hi, hi, WALL), (hi, B / 2, Hb), s.box_rgba, **fr)
    _box(box, 'box_wall3', (-hi, -B / 2, WALL), (hi, -hi, Hb), s.box_rgba, **fr)

    # the lid: plate, a tapered square skirt below it, a knob on top (body origin: the plate's underside centre)
    lid = wb.add_body(name='lid', pos=[s.box_xy[0] + s.lid_off[0], s.box_xy[1] + s.lid_off[1], Hb + 0.0003],
                      quat=[np.cos(s.box_yaw / 2), 0, 0, np.sin(s.box_yaw / 2)])
    lid.add_freejoint(name='lid')
    lid.explicitinertial = True
    lid.mass = s.lid_mass
    L = B / 2 + OVERHANG
    lid.ipos = [0, 0, LID_T]
    lid.inertia = [s.lid_mass * (4 * L ** 2) / 12] * 2 + [s.lid_mass * (8 * L ** 2) / 12]
    lf = dict(friction=[s.friction, 0.005, 0.0001])
    _box(lid, 'lid_plate', (-L, -L, 0), (L, L, LID_T), s.lid_rgba, **lf)
    a = s.skirt_half()
    hs = SKIRT_H / 2 / np.cos(SKIRT_TAPER)
    for k in range(4):
        ang = k * np.pi / 2
        qz = np.array([np.cos(ang / 2), 0, 0, np.sin(ang / 2)])
        qy = np.array([np.cos(SKIRT_TAPER / 2), 0, np.sin(SKIRT_TAPER / 2), 0])
        q = np.zeros(4)
        mujoco.mju_mulQuat(q, qz, qy)
        rc = a - SKIRT_T / 2 - hs * np.sin(SKIRT_TAPER)
        lid.add_geom(name=f'lid_skirt{k}', type=mujoco.mjtGeom.mjGEOM_BOX, size=[SKIRT_T / 2, a, hs],
                     pos=[rc * np.cos(ang), rc * np.sin(ang), -SKIRT_H / 2], quat=q.tolist(), rgba=list(s.lid_rgba),
                     group=1, condim=4, friction=[0.5, 0.005, 0.0001])
    lid.add_geom(name='knob', type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[s.knob_r, s.knob_h / 2],
                 pos=[0, 0, LID_T + s.knob_h / 2], rgba=knob_rgba(s), group=1, condim=4,
                 friction=[0.8, 0.005, 0.0001])

    toy = wb.add_body(name='toy', pos=[s.toy_xy[0], s.toy_xy[1], 0.0002],
                      quat=[np.cos(s.toy_yaw / 2), 0, 0, np.sin(s.toy_yaw / 2)])
    toy.add_freejoint(name='toy')
    toy.explicitinertial = True
    toy.mass = s.toy_mass
    toy.ipos = [0, 0, s.toy / 2]
    toy.inertia = [s.toy_mass * s.toy ** 2 / 6] * 3
    toy.add_geom(name='toy', type=mujoco.mjtGeom.mjGEOM_BOX, size=[s.toy / 2] * 3, pos=[0, 0, s.toy / 2],
                 rgba=list(s.toy_rgba), group=1, condim=4, friction=[s.friction, 0.005, 0.0001],
                 solref=[0.004, 1], solimp=[0.95, 0.99, 0.001, 0.5, 2])
    add_cameras(spec, s.cam_pos, s.cam_target, 55.0, view_pos=(0.50, -0.42, 0.32), view_target=(0.17, -0.03, 0.03))
    return spec.compile()


# ---------------------------------------------------------------- scoring (simulator state, after the program)
def fold90(a):
    """Angle folded to [-45, 45) deg (a square's symmetry), in rad."""
    return (a + np.pi / 4) % (np.pi / 2) - np.pi / 4


def finish(rb, d, truth, s, log, result, recorder):
    """Success: the block is inside the box (its centre inside the box's inner outline and below the rim), the lid
    is seated on the box (its plate's underside within 2.5 mm of the rim and level within 3 deg: only possible with
    the skirt inside the opening, i.e. lined up), and the box has not been dragged (less than 15 mm, 8 deg).
    Failure labels: a label the program returned is kept; else box_moved, not_placed (the block lies on the table
    within 2 cm of where it was), dropped (on the table elsewhere), not_inside (anywhere else: on the lid, on the
    rim...), not_covered (the block is in the box but the lid is not seated)."""
    result['sim_time_s'] = round(rb.t, 2)
    rb.hold(STAND_S)
    pb, Rb = truth('box')
    pl, Rl = truth('lid')
    pt, Rt = truth('toy')
    yb = float(np.arctan2(Rb[1, 0], Rb[0, 0]))
    shift = float(np.linalg.norm(pb[:2] - np.asarray(s.box_xy)))
    turned = float(np.degrees(abs(fold90(yb - s.box_yaw))))
    tc = pt + Rt[:, 2] * s.toy / 2                            # the block's centre
    loc = Rb.T @ (tc - pb)
    inside = abs(loc[0]) < s.inner_half() and abs(loc[1]) < s.inner_half() and WALL - 0.002 < loc[2] < s.Hb
    dz = float(pl[2] - (pb[2] + s.Hb))
    tilt = float(np.degrees(np.arccos(np.clip(Rl[2, 2], -1, 1))))
    yaw_err = float(np.degrees(abs(fold90(np.arctan2(Rl[1, 0], Rl[0, 0]) - yb))))
    seated = abs(dz) < SEAT_TOL and tilt < TILT_MAX
    result.update(toy_in=bool(inside), lid_dz_mm=round(dz * 1000, 1), lid_tilt_deg=round(tilt, 1),
                  lid_yaw_err_deg=round(yaw_err, 1), lid_off_mm=round(float(np.linalg.norm(pl[:2] - pb[:2])) * 1000, 1),
                  box_shift_mm=round(shift * 1000, 1), box_turn_deg=round(turned, 1),
                  toy_final=np.round(tc, 4).tolist())
    if result['failure'] is None:
        on_table = tc[2] < s.toy / 2 + 0.004
        if shift > MOVED_TOL or turned > TURNED_TOL:
            result['failure'] = 'box_moved'
        elif not inside:
            if on_table and np.linalg.norm(tc[:2] - np.asarray(s.toy_xy)) < 0.02:
                result['failure'] = 'not_placed'
            elif on_table:
                result['failure'] = 'dropped'
            else:
                result['failure'] = 'not_inside'
        elif not seated:
            result['failure'] = 'not_covered'
        else:
            result['success'] = True
    result['log'] = log
    if recorder:
        recorder.end(result)
    return result
