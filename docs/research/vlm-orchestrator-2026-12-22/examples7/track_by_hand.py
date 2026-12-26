"""A part that can only move along a line (a drawer): gripped by its knob, moved along the line, let go gently. Then something is put in."""
from lib7 import *


# [doc
def along(r, spot, width, top, floor, d, by, az):
    """Grip what stands at `spot` (xyz), move it by `by` m along the unit vector d (xy), let go and leave. Returns the m moved, or a Why."""
    d = np.r_[d, 0.0]

    def whole_way(plan):
        q, worst = plan.q_at, 0.0
        for u in np.linspace(0, 1, 9):
            p, R = plan.tcp_for(np.asarray(spot) + d * by * u)
            q, off, turned = r.ik(p, R, q)
            worst = max(worst, off + 0.02 * turned)
        return worst < 0.004, 50 * worst

    held, why = pick(r, lambda attempt: plan_grasp(r, spot[:2], width, top, z=spot[2], floor=floor, ref=spot, az=az, check=whole_way,
                                                   first_ok=False, flip=attempt == 1),
                     retries=1, lift=0.0, back_up=0.05, track_max=None)          # it cannot be lifted
    if held is None:
        return why
    p0, R = r.tcp(), held.R()
    moved = by
    for x in np.arange(0.01, abs(by) + 0.005, 0.01) * np.sign(by):     # 1 cm at a time: does the hand keep up?
        r.move_line(p0 + d * x, R, 0.35)
        if np.linalg.norm(r.tcp_measured() - r.tcp()) > 0.006:         # something holds it: an end stop
            moved = float((r.tcp_measured() - p0) @ d)
            break
    r.relax(R)                                                         # stop pushing before letting go
    r.open(held.plan.gap_open)
    r.lift(0.05, R, 0.8)
    r.home()
    return moved

# doc]


def seen_at(sc, k, moved):
    """How far the knob k is out now, by the camera (m): letting go can move a drawer by a centimetre. None: not seen."""
    P = sc.P[(sc.P[:, 2] > k.bottom + 0.001) & (sc.P[:, 2] < k.top + 0.002)]
    out, side = (P[:, :2] - k.base) @ k.normal, (P[:, :2] - k.base) @ [-k.normal[1], k.normal[0]]
    tip = out[(abs(side) < 0.02) & (abs(out - moved - k.reach) < 0.025)]
    return None if len(tip) < 15 else float(np.percentile(tip, 98)) - k.reach


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        parts = sc.all('block') + sc.all('board')
        if len(parts) < 2:
            return s.fail('perception', parts=len(parts))
        cab = max(parts, key=lambda p: p.length * p.width)
        marker = min((p for p in parts if p != cab), key=lambda p: abs(p.width - 0.021))
        knobs = protrusions(cab)
        if not knobs:
            return s.fail('perception', knob=False)
        k = knobs[0]
# [doc


# in run(): k = protrusions(cab)[0], cab = the cabinet
    az = np.arctan2(k.normal[0], -k.normal[1])                         # the jaws close along the cabinet's face
    out = k.normal * (k.reach + 0.013) / 2                             # the pads are 16 mm wide: clear of the face, over the knob's tip
    grip = lambda moved: dict(spot=np.r_[k.base + k.normal * moved + out, k.z], width=min(k.width, k.top - k.bottom), top=cab.top + 0.005,
                              floor=k.z - k.width / 2, d=k.normal, az=[az, az + np.pi])
    with step(r, 'open') as s:
        moved = along(r, by=0.066, **grip(0.0))
        if isinstance(moved, str):
            return s.fail(moved)
# doc]
    with step(r, 'marker in') as s:
        sc = see(r)
        mk = sc.get(marker)
        moved = seen_at(sc, k, moved)
        if mk is None or moved is None:
            return s.fail('perception', marker=mk is not None, knob=moved is not None)
        inside = k.base - k.normal * 0.006 + k.normal * moved / 2      # the middle of the part of the drawer that is out
        dest = place_at(inside, z=0.010, hover=cab.top + 0.012, clear=[(cab.center, 0.08, cab.top)], orient=('axis', az), open_to=mk.width + 0.006)
        held, why = pick_for(r, mk, dest)
        if held is None:
            return s.fail(why)
        why = put(r, held, dest)
        if why:
            return s.fail(why)
    with step(r, 'close') as s:
        back = along(r, by=-(moved + 0.010), **grip(moved))
        if isinstance(back, str):
            return s.fail(back)
    return None
