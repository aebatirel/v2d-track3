"""The kit's rack task with plates that are hard to hold (milestone 7, H22): slippery (friction 0.25-0.40, a wet glazed plate) and heavy
(60-120 g instead of 15-35 g). Everything else, and the scoring, is the kit's sim/rack.py."""
import numpy as np
from sim import rack as K
from sim.rack import FAILURES, METRICS, build, finish  # noqa: F401
from actions import load_skill
SETTLE, SKILL = 0.3, load_skill('rack')


def sample_scene(rng, cal_err=None):
    s = K.sample_scene(rng, cal_err)
    s.plate.friction, s.plate.mass = float(rng.uniform(0.25, 0.40)), float(rng.uniform(0.060, 0.120))
    return s
