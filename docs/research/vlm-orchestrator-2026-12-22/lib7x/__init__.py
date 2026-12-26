"""The control of milestone 9: action library v7 without its general step (the same core, the same worked examples of the low level). API_v7x.md.
from lib7x import *"""
from lib7.core import *                      # noqa: F401,F403
from lib7.core import __all__                # noqa: F401
from lib7 import core as _c

_c.ON_TOP = ''                               # the step does not exist here: no message names it
