"""Milestone 5 plumbing check (not a task attempt): one look on library v4, then return None so the scorer judges
the untouched scene. Run through run_vlm.run_trials on each new task's practice scenes, after the freeze."""
from lib4 import *


def run(r, sk):
    with step(r, 'look'):
        sc = see(r)
        r.log('plumb', kinds=[p.kind for p in sc.parts], n=len(sc.parts))
    return None
