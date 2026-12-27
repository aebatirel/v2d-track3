"""Keep working until the job is done: an option, off by default (PLAN.md, "Retry option", 2026-12-27).

**resume(program, r, sk, tries, check)** runs a program as it is, and does not stop at the first failure:
1. every call to the library and to the robot is recorded with its answer;
2. after a failure (the program returns a label, raises an error, or `check` finds the job not done) the arm puts down what it holds, folds
   away and looks;
3. an action that came undone (a part put down is not where it was put, a lid not back at its stop) is done again by itself: the same part, the same
   goal, the library's own choice of grasp;
4. if the program had stopped, it runs again from its first line. An action that was completed and still holds, as far as the camera can tell, is answered from the
   record and not done a second time. Everything else is live, and the parts the program holds have been brought up to date with the new look;
5. if that does not get any further and the scene looks like the one at the start (the lid is shut again, the cube lies on the table again), the next
   run starts from nothing. If it does not, a program written for the start has no business there: it stops and says why.
It ends when the program ends without a failure and `check` agrees, or after `tries` runs; then the last failure is returned.

check(r, sc, first) -> None (done), a short label, or (label, part) if one part is out of place: the goal as the camera sees it; r is the robot, sc a new look, first the look at the start.
Without it only failures that the program reports, and actions that came undone, are noticed.

**work(r, jobs, tries, ...)** is the same idea for new programs: jobs with a `done` test each, done in order until all of them hold.

Only the camera and the arm's own sensors are used. tries=1 is the program as it always ran."""
import inspect
from dataclasses import replace

import numpy as np
from lib7 import core as C
from lib7 import paths as W
from lib7.core import Held, Part, Scene

COMMITS = ('put', 'move_along', 'push', 'turn', 'slide', 'pour_into', 'let_go')      # they change the scene for good; a grasp does not: the part is put down again
QUIET = ('log', 'report', 'show', 'checkpoint')
PUT_OFF, PUT_TOP = 0.009, 0.010          # m: a part this far from where it was put (or from the height it should have there) has come away from it
TRACK_OFF = 0.004                        # m: ... on its track, from where it was left
FELL = 0.08                              # m: a part that fell off its place lies no further away
NEAR = 0.03                              # m: matched by its place, if its id is new


class _Differs(Exception):
    """The program took another way than on the run that was recorded."""


class _Robot:
    """The robot the program gets: every call goes through the record."""

    def __init__(self, keeper, r):
        object.__setattr__(self, '_keeper', keeper)
        object.__setattr__(self, '_real', r)

    def __getattr__(self, name):
        x = getattr(object.__getattribute__(self, '_real'), name)
        if not callable(x) or name in QUIET:
            return x
        return lambda *a, **kw: self._keeper.call('r.' + name, x, a, kw)

    def __setattr__(self, name, value):
        raise AttributeError('the robot API is read-only')


def _real(x):
    return object.__getattribute__(x, '_real') if type(x) is _Robot else x


def _ok(name, out):
    """Did this call do what it was asked to?"""
    if name in ('put', 'pour_into'):
        return not out
    if isinstance(out, tuple) and len(out) == 2:
        return out[0] is not None
    return out is not False


def fold_if_out(r):
    """Fold the arm, if it is not folded already (then nothing moves, and the last look still holds)."""
    if np.abs(np.asarray(r.q, float)[:5] - np.asarray(C.ARM_HOME, float)[:5]).max() > 0.05:
        C.fold(r)


def size_of(part):
    """The longest side of a part (m), however it stands."""
    return float(max(part.length, part.width, part.top - (part.base or 0.0)))


def like_start(first, sc):
    """Does the scene hold the same things as at the start, wherever they are (as many parts, of the same kinds and sizes)?"""
    a, b = list(first.parts), list(sc.parts)
    if len(a) != len(b):
        return False
    for p in a:
        q = next((q for q in b if q.kind == p.kind and abs(q.top - p.top) < 0.006 and abs(q.length - p.length) < 0.010 and (q.open is None) == (p.open is None)), None)
        if q is None:
            return False
        b.remove(q)
    return True


class Keeper:
    def __init__(self, r):
        self.r, self.rec, self.old, self.i, self.live, self.keep, self.first = r, [], [], 0, True, {}, None

    # ------------------------------------------------------------------ the record
    def call(self, name, f, a, kw):
        a = tuple(_real(x) for x in a)
        kw = {k: _real(v) for k, v in kw.items()}
        if not self.live and self.i < len(self.old):
            e = self.old[self.i]
            if e['skip']:
                if e['name'] != name:
                    raise _Differs(f"{name} instead of {e['name']}")
                self.i += 1
                self.rec.append(e)
                return e['out']
        if not self.live:                                       # the first call that is not in the record: from here on it is real
            self.live = True
            self.refresh()
        out = f(*a, **kw)
        base = name[2:] if name.startswith('r.') else name
        e = dict(name=name, out=out, skip=False, commit=base in COMMITS and _ok(base, out), a=a)
        if e['commit']:
            e['holds'] = self.expect(base, a, out)
        self.rec.append(e)
        if e['commit'] and self.i < len(self.old):              # this action was missing; what came after it may still hold
            j = next((j for j in range(self.i, len(self.old)) if self.old[j]['commit']), len(self.old) - 1) + 1
            if j < len(self.old) and self.old[j]['skip']:
                self.i, self.live = j, False
            else:
                self.old = self.old[:self.i]
        return out

    @staticmethod
    def expect(name, a, out):
        """What the camera should see from now on: (part id, what, value), or None if that cannot be said."""
        if name == 'put' and hasattr(a[2], 'xy') and not hasattr(a[2], 'insert'):
            info = a[1].plan.info
            if info.get('part') is not None and info.get('height') is not None:
                return info['part'].id, 'at', np.r_[np.asarray(info.get('target', a[2].xy), float)[:2], a[2].z + info['height'], size_of(info['part']), info['part'].length, info['part'].width]
        if name == 'move_along' and out[0].path.kind == 'track' and out[0].path.feature is None:
            return a[1].part.id, 'track', out[0].path
        if name == 'move_along':
            return a[1].part.id, 'hinge', out[0].path
        return None

    # ------------------------------------------------------------------ which actions still hold
    def judge(self, sc, wrong=None):
        """wrong: a Part that the goal check found out of place: the action that put it there does not hold. Mark the recorded calls to be answered from the record: those up to a completed action that still holds. Returns the names of the
        completed actions that came undone."""
        undone, last, start = [], {}, 0
        for k, e in enumerate(self.rec):
            if e['commit'] and e.get('holds'):
                last[e['holds'][0]] = k                          # a later action on the same part takes the place of an earlier one
        self.broken = []
        for k, e in enumerate(self.rec):
            e['skip'] = False
            if not e['commit']:
                continue
            off = None
            if e.get('holds') and last[e['holds'][0]] == k:
                off = self.away(sc, e['holds'])
                if wrong is not None and e['holds'][1] == 'track' and wrong.id == e['holds'][0]:
                    off = off or 'not where the goal wants it'
                if wrong is not None and e['holds'][1] == 'at' and (wrong.id == e['holds'][0] or np.linalg.norm(np.asarray(wrong.center, float)[:2] - e['holds'][2][:2]) < NEAR):
                    off = off or 'not where the goal wants it'
            for x in self.rec[start:k + 1]:
                x['skip'] = off is None
            if off is not None:
                undone.append(f"{e['name']}: {off}")
                self.broken.append(e)
            start = k + 1
        return undone

    def now(self, sc, holds):
        """The part an action moved, in this look: by its id, else (one that was put down) something as tall, near where it was put."""
        pid, what, x = holds
        known = {q.id for q in self.first.parts}
        p = sc.get(pid)
        if p is not None and what == 'at' and max(p.length, p.width) > x[3] + 0.010:      # another, larger thing got its number: the part itself is out of sight
            return None
        if p is None and what == 'at':
            near = [q for q in sc.parts if abs(q.top - x[2]) < 0.008 and np.linalg.norm(np.asarray(q.center, float)[:2] - x[:2]) < NEAR and q.width < 0.06]
            p = min(near, key=lambda q: np.linalg.norm(np.asarray(q.center, float)[:2] - x[:2]), default=None)
            if p is None and len(x) > 4:                                                  # ... or it fell off: something of its size that was not there before, nearby
                new = [q for q in sc.parts if q.id not in known and abs(q.length - x[4]) < 0.010 and abs(q.width - x[5]) < 0.006 and
                       np.linalg.norm(np.asarray(q.center, float)[:2] - x[:2]) < FELL]
                p = new[0] if len(new) == 1 else None
        return p

    def repair(self, sc):
        """Do the actions that came undone again, each by itself. Returns how many were done; the others are left to the program."""
        r, n = self.r, 0
        for e in self.broken:
            pid, what, x = e['holds']
            p, why = self.now(sc, e['holds']), None
            if p is None:
                continue
            if what == 'at':
                place = e['a'][2]
                under = [q for q in sc.parts if q.id != p.id and abs(q.top - place.z) < 0.006 and place.z > 0.01 and np.linalg.norm(np.asarray(q.center, float)[:2] - place.xy) < 0.02]
                xy = np.asarray(place.xy, float)[:2] if not under else np.asarray(under[0].center, float)[:2]      # what it stands on may have moved a little
                place = replace(place, xy=xy)
                held, why = C.pick_for(r, p, place)
                why = C.put(r, held, place) if held is not None else why
                if not why:
                    e['holds'] = (p.id, 'at', np.r_[np.asarray(held.plan.info.get('target', xy), float)[:2], place.z + held.plan.info['height'], x[3:]])
                elif held is not None and C.check_holding(r, held)['ok']:
                    self.put_down(held)
            elif what == 'track' and x.stop:
                s, shut = self.along(sc, pid, p, x), float(np.sign(x.amount) or -1.0)     # shut: the sign of the way back to its stop
                if s is None:
                    continue
                way = W.along_track(p, x.d * shut, max(0.0, -s * shut) + 0.004)              # from the knob as it is seen now, a little past the stop
                res, why = W.move_along(r, way)
                if res is not None:
                    e['holds'] = (pid, 'track', x)
            else:
                continue
            fold_if_out(r)
            r.log('repair', action=e['name'], part=p.id, failed=str(why) if why else None, detail=getattr(why, 'detail', None))
            n += not why
            sc = self.sc = C.see(r, show=False)
        return n

    def put_down(self, held):
        r, part = self.r, held.plan.info.get('part')
        place = None if part is None else C.place_aside(r, part)
        why = 'no place' if place is None else C.put(r, held, place)
        r.log('retry_put_down', part=None if part is None else part.id, why=str(why) if why else None)
        if why:
            C.let_go(r, held, home=False)

    def shifted(self, sc, pid):
        """How far the thing that a moved part belongs to (the box under a knob) has itself moved since the start (m, xy); zeros if that cannot be seen."""
        p0 = self.first.get(pid)
        base0 = None if p0 is None or p0.on is None else self.first.get(p0.on)
        base = None if base0 is None else sc.get(base0)
        if base is None or abs(base.length - base0.length) > 0.004 or abs(base.width - base0.width) > 0.004:
            return np.zeros(2)
        return np.asarray(base.center, float)[:2] - np.asarray(base0.center, float)[:2]

    def along(self, sc, pid, p, x):
        """How far a part stands along its track (m) from where it was at the start, seen from the box it runs on; None if it was not seen then."""
        p0 = self.first.get(pid)
        return None if p0 is None else float((np.asarray(p.center, float)[:2] - self.shifted(sc, pid) - np.asarray(p0.center, float)[:2]) @ x.d[:2])

    def away(self, sc, holds):
        """In words how far the thing is from where that action left it, or None (it is there, or it cannot be seen)."""
        pid, what, x = holds
        p = self.now(sc, holds)
        if p is None:
            return None
        if what == 'at':
            d, dz = float(np.linalg.norm(np.asarray(p.center, float)[:2] - x[:2])), float(p.top - x[2])
            return f'{d * 1000:.0f} mm off its place, {dz * 1000:+.0f} mm in height' if d > PUT_OFF or abs(dz) > PUT_TOP else None
        if what == 'track' and p.kind in ('lid', 'knob', 'block'):
            left = self.along(sc, pid, p, x)
            left = None if left is None else left - (0.0 if x.stop else x.s0)
            if left is not None and x.stop and left * x.amount > 0:                          # past the stop: it is shut, and the thing has moved a little
                return None
            return f'{left * 1000:+.0f} mm from where it was left' if left is not None and abs(left) > TRACK_OFF else None
        return None

    # ------------------------------------------------------------------ the parts the program holds
    def things(self):
        """Every Part, Scene and Path that the program was given so far."""
        parts, scenes, ways, seen = [], [], [], set()

        def walk(x, depth=0):
            if x is None or id(x) in seen or depth > 5:
                return
            if isinstance(x, Part):
                seen.add(id(x))
                parts.append(x)
                walk(x.on, depth + 1)
            elif isinstance(x, Scene):
                seen.add(id(x))
                scenes.append(x)
                for p in x.parts:
                    walk(p, depth + 1)
            elif isinstance(x, W.Path):
                seen.add(id(x))
                ways.append(x)
                walk(x.part, depth + 1)
            elif isinstance(x, Held):
                walk(x.plan.info.get('part'), depth + 1)
            elif isinstance(x, dict):
                seen.add(id(x))
                for v in x.values():
                    walk(v, depth + 1)
            elif isinstance(x, (list, tuple)):
                for v in x:
                    walk(v, depth + 1)
        for e in self.rec:
            walk(e['out'])
        return parts, scenes, ways

    def refresh(self):
        """Bring what the program holds up to date with the last look (undone by restore() before the record is played again)."""
        sc = self.sc
        parts, scenes, ways = self.things()
        for x in parts + scenes + ways:
            self.keep.setdefault(id(x), (x, dict(x.__dict__)))
        fresh = {}
        for p in parts:
            q = sc.get(p.id)
            if q is not None and q.kind == p.kind:
                fresh[id(p)] = dict(q.__dict__)
        for w in ways:                                          # how far along its way the part is now
            p = sc.get(w.part.id)
            if p is None:
                continue
            s0 = w.s0
            if w.kind == 'track' and w.feature is None and p.kind in ('lid', 'knob'):
                s0 = float((np.asarray(p.center, float)[:2] - w.at(0.0)[:2]) @ w.d[:2])
            elif w.kind == 'hinge' and p.open is not None:
                s0 = float(np.sign(w.s0 or 1.0) * p.open)
            if w.stop and abs(s0) > 1e-6:                       # a way back: all of what is left
                w.s0, w.amount = s0, -s0
        for p in parts:
            if id(p) in fresh:
                p.__dict__.update(fresh[id(p)])
        for s in scenes:
            have = {p.id for p in s.parts}
            s.parts = [p for p in s.parts] + [q for q in sc.parts if q.id not in have]
            s.P, s.rgb, s.P_all = sc.P, sc.rgb, sc.P_all

    def restore(self):
        for x, d in self.keep.values():
            x.__dict__.clear()
            x.__dict__.update(d)
        self.keep = {}

    # ------------------------------------------------------------------ between two runs
    def tidy(self):
        """Put down what is in the hand, fold away."""
        r, held = self.r, None
        for e in reversed(self.rec):
            if e['commit'] and e['name'] in ('put', 'let_go', 'r.let_go'):
                break
            if isinstance(e['out'], tuple) and isinstance(e['out'][0], Held):
                held = e['out'][0]
                break
        if held is not None and C.check_holding(r, held)['ok']:
            self.put_down(held)
        fold_if_out(r)

    def close(self):
        """The run is over. If it stopped while it did a middle action again, what came after that one was done before and stays in the record."""
        if self.live and self.i < len(self.old):
            self.rec = list(self.old)

    def begin(self, scratch):
        """Get ready for another run: from the record, or (scratch) from nothing."""
        self.restore()
        self.old = [] if scratch else self.rec
        self.rec, self.i = [], 0
        self.live = not self.old


def _wrap(prog, keeper):
    """A copy of the program's names in which every library function that takes the robot goes through the record."""
    g, was = prog.run.__globals__, {}
    for k, f in list(g.items()):
        lib = getattr(f, '__module__', None) or ''
        if lib.split('.')[0] not in ('lib7', 'lib7x', 'actions2', 'actions') or not callable(f):
            continue
        if inspect.isclass(f):
            if f.__name__ == 'step':
                was[k] = f
                g[k] = lambda r, *a, _f=f, **kw: _f(_real(r), *a, **kw)
            continue
        if next(iter(inspect.signature(f).parameters), None) == 'r':
            was[k] = f
            g[k] = lambda *a, _f=f, _k=f.__name__, **kw: keeper.call(_k, _f, a, kw)
    return g, was


def resume(prog, r, sk, tries=1, check=None, **kw):
    """Run prog.run(r, sk) up to `tries` times, each time from where the last run stopped (see the top of this file)."""
    if tries <= 1:
        return prog.run(r, sk, **kw)
    k = Keeper(r)
    g, was = _wrap(prog, k)
    first, history, out = None, [], None
    try:
        for n in range(1, int(tries) + 1):
            err = None
            try:
                out = prog.run(_Robot(k, r), sk, **kw)
            except TimeoutError:
                r.log('retry', run=n, label='time_limit')
                return first or 'time_limit'
            except _Differs as e:
                out, err = 'differs', e
            except Exception as e:                               # a program error: another look may give it what it stumbled over
                out, err = 'crash', e
            k.tidy()
            k.close()
            sc = k.sc = C.see(r, show=False)
            k.first = k.first or next((e['out'] for e in k.rec if isinstance(e['out'], Scene)), sc)
            goal = None if out or check is None else check(r, sc, k.first)
            goal, wrong = goal if isinstance(goal, tuple) else (goal, None)
            undone = k.judge(sc, wrong)
            label = str(out) if out else str(goal) if goal else 'undone' if undone else None
            done = sum(e['commit'] for e in k.rec)
            r.log('retry', run=n, label=label, reported=bool(out), actions_done=done, undone=undone, error=None if err is None else f'{type(err).__name__}: {err}'[:200],
                  detail=getattr(out, 'detail', None))
            if label is None:
                return None
            first = label
            if n == tries:
                if err is not None and not isinstance(err, _Differs):
                    raise err
                return out if out else label
            if undone:
                fixed = k.repair(sc)
                if fixed == len(undone) and not out:            # the program had come to its end: is the job done now?
                    goal = None if check is None else check(r, k.sc, k.first)
                    goal, wrong = goal if isinstance(goal, tuple) else (goal, None)
                    undone = k.judge(k.sc, wrong)
                    if not goal and not undone:
                        r.log('retry', run=n, label=None, how='repaired')
                        return None
                else:
                    undone = k.judge(k.sc)
            now = (label, done)
            stuck = now in history or label == 'differs' or (not out and not undone)
            scratch = stuck and like_start(k.first, k.sc)
            if stuck and not scratch and (not out or label in ('unreachable', 'too_wide', 'differs')):      # it would only fail the same way again
                r.log('retry', run=n, label=label, how='gave up: the same again, and the scene is not like the start')
                if err is not None and not isinstance(err, _Differs):
                    raise err
                return out if out else label
            history = [] if scratch else history + [now]
            r.log('retry_from', how='nothing' if scratch else 'the record', kept=0 if scratch else sum(e['commit'] and e['skip'] for e in k.rec))
            k.begin(scratch)
    finally:
        g.update(was)
        k.restore()
    return first
