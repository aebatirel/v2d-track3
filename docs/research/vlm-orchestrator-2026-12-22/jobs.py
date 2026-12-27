"""Work as a list of jobs: keep going until every one of them is done (PLAN.md, "Retry option", part 1).

    from lib7 import *
    from jobs import Job, work

    def run(r, sk, tries=1):
        return work(r, [Job('cube in the chest', done=cube_in, do=put_cube), Job('lid shut', done=shut, do=shut_lid)], tries)

done(w) -> True if the job is done, as the last look (w.sc) shows it. do(w) -> None, or a failure label; it starts from whatever the scene is like now.
The robot looks, does the first job in the list that is not done, looks again, and so on. A job that comes undone is done again. It ends with None when
all are done, or with the last failure when one job was tried `tries` times or the time is up. tries=1: each job once, a failure ends it (no retry).

w, the world as the program knows it: w.r (robot), w.sc (the last look), w.first (the first), w.tried (times this job was begun before), and whatever the
program puts there (w.lid = ...). w.move(part, place) picks a part and puts it (None or a label)."""
from dataclasses import dataclass
from typing import Callable

from keep_going import fold_if_out
from lib7 import core as C


@dataclass
class Job:
    name: str
    done: Callable
    do: Callable


class World:
    def __init__(self, r):
        self.r, self.held, self.tried = r, None, 0
        self.first = self.sc = C.see(r)

    def look(self):
        self.sc = C.see(self.r)
        return self.sc

    def move(self, part, place, put=None, **kw):
        """pick_for and put in one; put=dict(...): options for put. While it runs, w.held is what is in the hand."""
        if part is None or place is None:
            return C.Why('perception' if part is None else 'unreachable', 'w.move: no part' if part is None else 'w.move: no place')
        self.held, why = C.pick_for(self.r, part, place, **kw)
        if self.held is None:
            return why
        why = C.put(self.r, self.held, place, **(put or {}))
        if not why:
            self.held = None
        return why

    def tidy(self):
        """After a failure: put down what is still in the hand, fold away."""
        r, held, self.held = self.r, self.held, None
        if held is not None and C.check_holding(r, held)['ok']:
            place = C.place_aside(r, held.plan.info['part'])
            if place is None or C.put(r, held, place):
                C.let_go(r, held, home=False)
        fold_if_out(r)


def work(r, jobs, tries=1, seconds=None):
    w, left, t0, last, went = World(r), {j.name: int(tries) for j in jobs}, float(r.t), None, 0
    while True:
        todo = next((j for j in jobs if not j.done(w)), None) if tries > 1 else (jobs[went] if went < len(jobs) else None)
        if todo is None:
            r.log('work', all_done=True, begun=went, s=round(float(r.t) - t0, 1))
            return None
        if left[todo.name] == 0 or seconds is not None and float(r.t) - t0 > seconds:
            r.log('work', all_done=False, gave_up=todo.name, begun=went, label=str(last or 'not_done'))
            return last or 'not_done'
        w.tried = int(tries) - left[todo.name]
        left[todo.name] -= 1
        went += 1
        r.log('job', name=todo.name, attempt=w.tried + 1, phase='begin')
        err = None
        try:
            why = todo.do(w)
        except TimeoutError:
            raise
        except Exception as e:                       # a program error: the next look may give it what it stumbled over
            if tries <= 1 or left[todo.name] == 0:
                raise
            why, err = 'crash', f'{type(e).__name__}: {e}'[:200]
        r.log('job', name=todo.name, attempt=w.tried + 1, phase='end', failed=str(why) if why else None, detail=getattr(why, 'detail', None) or err)
        if why:
            last = why
            if tries <= 1:
                return why
            w.tidy()
        w.look()
