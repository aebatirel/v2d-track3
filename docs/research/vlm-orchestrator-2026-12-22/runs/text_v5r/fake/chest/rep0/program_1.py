from lib5 import *

def run(r, sk):
    sc = see(r)
    r.event('n_parts', n=len(sc.parts))
    return 'perception'


