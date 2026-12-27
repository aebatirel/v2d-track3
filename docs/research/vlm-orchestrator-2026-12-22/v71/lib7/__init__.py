"""Action library v7 (milestone 9): core.py (v6.1 with its faults fixed) and paths.py (the general step). API_v7.md.  from lib7 import *"""
from . import core
from .core import *                          # noqa: F401,F403
from .core import __all__ as _core
from .paths import *                         # noqa: F401,F403
from .paths import __all__ as _paths

__all__ = list(_core) + list(_paths)

core.ON_TOP = "What stands on top (a lid's knob) goes along a path: move_along(r, along_track(part, direction, distance)) or about_hinge(...)"
