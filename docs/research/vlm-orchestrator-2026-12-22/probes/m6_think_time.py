"""Milestone 6: real computing time between a picture and the next move, which costs no simulated time.
python3 probes/m6_think_time.py <task> <program> <seed>   (one thread, this container; an upper bound for its load)"""
import os
import sys
import time
os.nice(19)
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import harness4                                        # noqa: E402,F401
import run_trials4 as T4                               # noqa: E402
import run_trials6 as T6                               # noqa: E402
import smooth6                                         # noqa: E402
B, look, add, seen, out = smooth6.SmoothRobot, smooth6.SmoothRobot.look, smooth6.SmoothRobot._add, [], []


def look2(self, *a):
    r = look(self, *a)
    seen[:] = [time.process_time(), len(self._P) * self._arm.ctrl_dt]
    return r


def add2(self, S):
    if seen:
        out.append((round(time.process_time() - seen[0], 2), round(seen[1], 2)))
        seen.clear()
    return add(self, S)


B.look, B._add = look2, add2
T6.KIND = 'smooth'
T4.CFG.update(task=sys.argv[1] if sys.argv[1].startswith('kit:') else os.path.abspath(sys.argv[1]),
              program=os.path.abspath(sys.argv[2]), api='v2', time_limit=60, wall_limit=1800, oracle=False)
r = T6.one(int(sys.argv[3]))
print(os.path.basename(sys.argv[2]), sys.argv[3], r['success'], 'scene', r['motion']['motion_s'], 's; (CPU s from picture to next move, s of motion still queued then):', out)
