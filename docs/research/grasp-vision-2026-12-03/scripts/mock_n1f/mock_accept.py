import sys, runpy, numpy as np
sys.path.insert(0, '/home/user/v2d-track3/pipeline')
import hand_guard
hand_guard.ACCEPT_M = 0.08          # mock only: let the fake carried pose (6-7 cm from the hand) pass, to exercise accept + interpolation
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name='__main__')
