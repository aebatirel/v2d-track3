"""Sliding-lid box on library v6.1, written after the 24 model sessions (PLAN.md, milestone 8).
No helper slides a part by a knob on its top (`slide` takes a knob on a side), nor picks a part out of a box that is
seen as one thing, so both are built from the lower level: plan_grasp + grab on the knob, r.move_line along the box,
the block's top read from the points inside the opening. Numbers from the task text: walls 4 mm, travel 7.8-8.6 cm,
block 1.9-2.2 cm wide and 3.0-3.4 cm tall in the middle of the opening."""
from lib61 import *

WALL, TRAVEL = 0.004, 0.082
PULLS = (0.077, 0.072, 0.067)     # m: short of the shortest end stop (7.8 cm); 6.7 cm still lets the fingers in
BLOCK_W = 0.0205
FINGER = 0.013          # m: a finger's thickness behind its pad


def rect(Q):
    """Rectangle of least area round the xy points Q: centre, unit vector along the long side, (length, width)."""
    best = None
    for a in np.radians(np.arange(0, 90, 1.0)):
        u, v = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
        lo = np.array([np.percentile(Q @ u, 1), np.percentile(Q @ v, 1)])
        hi = np.array([np.percentile(Q @ u, 99), np.percentile(Q @ v, 99)])
        d = hi - lo
        if best is None or d[0] * d[1] < best[0]:
            m = (lo + hi) / 2
            best = (d[0] * d[1], m[0] * u + m[1] * v, u if d[0] >= d[1] else v, tuple(sorted(d, reverse=True)))
    return best[1:]


def knob_at(P, c, u, v, L, W, top, near=None):
    """The knob: points inside the lid's track that stand clear above the lid (near: where it was left, m)."""
    s, t = (P[:, :2] - c) @ u, (P[:, :2] - c) @ v
    K = P[(np.abs(s) < L / 2 + 0.095) & (np.abs(t) < 0.025) & (P[:, 2] > top + 0.009) & (P[:, 2] < top + 0.026)]
    if near is not None:
        K = K[np.linalg.norm(K[:, :2] - near, axis=1) < 0.022]
    if len(K) < 40:
        return None
    lo, hi = np.percentile(K, 2, axis=0), np.percentile(K, 98, axis=0)
    return Rec(xy=(lo[:2] + hi[:2]) / 2, top=float(hi[2]), width=float(np.clip((hi - lo)[:2].mean(), 0.016, 0.020)))


def knob_grasp(r, xy, k, top, u_az, later=()):
    az = [u_az + np.radians(o) + f for o in (0, 15, -15, 30, -30) for f in (0, np.pi)]
    return plan_grasp(r, xy, k.width, k.top, floor=top, ref=np.r_[xy, top], az=az, later=list(later), first_ok=False,
                      clear=0.010, open_extra=0.018)                      # the camera is up to 7 mm off


def move_knob(r, k, top, d, dist, u_az):
    """Grasp the knob from above, move it dist along d, let go; returns None or a label."""
    c3 = np.r_[k.xy, top]
    goal = c3 + np.r_[d * dist, 0.0]

    def find(attempt):
        return knob_grasp(r, k.xy, k, top, u_az, [pose(goal)])

    held, why = pick(r, find, retries=2, tag='knob', lift=0.0, track_max=None)
    if held is None:
        return why
    R, p0 = held.R(), r.tcp()
    r.move_line(p0 + np.r_[d * dist, 0.0], R, abs(dist) / 0.04)
    r.hold(0.2)
    r.log('knob_moved', by_mm=round(float((r.tcp_measured() - p0)[:2] @ d) * 1000, 1))
    let_go(r, held, step_off=0.008, up=0.045)                            # off the knob first, or it drags the box along
    return None


def run(r, sk):
    with step(r, 'look') as s:
        sc = see(r)
        parts = sorted(sc.parts, key=lambda p: -p.length * p.width)
        if len(parts) < 2:
            return s.fail('perception', parts=len(parts))
        box = parts[0]
        ped = [p for p in parts[1:] if p.kind != 'knob']
        if not ped:
            return s.fail('perception', pedestal=False)
        ped = ped[0]
        P = sc.P_all
        near = P[np.linalg.norm(P[:, :2] - box.center, axis=1) < 0.085]
        top = float(np.median(near[(near[:, 2] > 0.038) & (near[:, 2] < 0.056)][:, 2]))
        c, u, (L, W) = rect(near[np.abs(near[:, 2] - top) < 0.004][:, :2])
        v = np.array([-u[1], u[0]])
        k = knob_at(P, c, u, v, L, W, top)
        if k is None:
            return s.fail('perception', knob=False)
        if (k.xy - c) @ u < 0:
            u, v = -u, -v
        s.note(top=round(top, 4), L=round(L, 4), W=round(W, 4), knob=np.round(k.xy, 4).tolist(), knob_top=round(k.top, 4))
        u_az = float(np.arctan2(u[1], u[0]))
    with step(r, 'open') as s:
        pull = next((x for x in PULLS if all(knob_grasp(r, k.xy + u * (x + e), k, top, u_az).ok for e in (0, 0.007))), PULLS[-1])
        s.note(pull=pull)                                          # as far as the knob can still be grasped again to close it
        why = move_knob(r, k, top, u, pull, u_az)
        if why:
            return s.fail(why)
    with step(r, 'find block') as s:
        P = see(r).P_all
        e = c + u * (-L / 2 + (WALL + TRAVEL) / 2)                 # the middle of the opening
        a, b = (P[:, :2] - e) @ u, (P[:, :2] - e) @ v
        B = P[(np.abs(a) < 0.021) & (np.abs(b) < 0.021) & (P[:, 2] > 0.024) & (P[:, 2] < top - 0.004)]
        if len(B) < 30:
            return s.fail('perception', block_points=len(B))
        b_top = float(np.percentile(B[:, 2], 90))
        T = B[B[:, 2] > b_top - 0.004]
        bc, bu, bs = rect(T[:, :2])
        k2 = knob_at(P, c, u, v, L, W, top, near=k.xy + u * (pull + 0.003))
        s.note(n=len(B), off_mm=np.round([(bc - e) @ u * 1000, (bc - e) @ v * 1000], 1).tolist(), size=np.round(bs, 4).tolist(),
               b_top=round(b_top, 4), knob_moved_mm=None if k2 is None else round(float((k2.xy - k.xy) @ u) * 1000, 1))
        if k2 is None:
            return s.fail('perception', knob_after=False)
    with step(r, 'block') as s:
        ref = np.r_[bc, WALL]
        goal = np.r_[ped.center, ped.top + 0.001]
        over = max(top + 0.012, ped.top + 0.02)
        a0 = float(np.arctan2(bu[1], bu[0]))

        q = float((bc - c) @ v)                                    # the block across the box, from its middle

        def find(attempt):
            plans = []
            for side in (1, -1):                                   # jaws close across the box's width: there is the most room
                a = float(np.arctan2(v[1], v[0])) + (0 if side > 0 else np.pi)
                a += wrap(a0 - a + np.pi / 4) % (np.pi / 2) - np.pi / 4          # square to the block's nearest face
                room = [W / 2 - WALL - BLOCK_W / 2 - FINGER + side * q, W / 2 - WALL - BLOCK_W / 2 - FINGER - side * q]
                plans.append(plan_grasp(r, bc, BLOCK_W, b_top, floor=WALL, ref=ref, az=a,
                                        clear=float(np.clip(room[0] / 2, 0.004, 0.010)),
                                        open_extra=float(np.clip(room[1] / 2, 0.004, 0.010)),
                                        later=[pose(np.r_[bc, over]), pose(np.r_[ped.center, over]), pose(goal)]))
            return min(plans, key=lambda x: x.cost)

        held, why = pick(r, find, retries=1, tag='block', set_down=0.002)
        if held is None:
            return s.fail(why)
        s.note(moving_finger=round(float(np.degrees(wrap(held.plan.az - u_az)))))
        carry(r, held, np.r_[ped.center, ped.top + 0.012], height=over, clear=[(k2.xy, 0.035, k2.top)])
        if not check_holding(r, held)['ok']:
            return s.fail('dropped')
        lower(r, held, goal)
        let_go(r, held, open_to=held.plan.width + 0.012, up=0.05)
    with step(r, 'close') as s:
        k3 = knob_at(see(r).P_all, c, u, v, L, W, top, near=k2.xy) or k2
        back = float((k3.xy - k.xy) @ u) + 0.007                   # a little past closed: it ends at the stop
        why = move_knob(r, k3, top, -u, back, u_az)
        if why:
            return s.fail(why)
    return None
