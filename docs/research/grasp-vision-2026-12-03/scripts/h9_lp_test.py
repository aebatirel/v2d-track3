"""Synthetic check of F7 H9 pad_contacts (no episode data): a rim pinch on a pot wall.
COM at the origin, wall at x = 0.0885..0.0915 m, jaw axis a = +x (finger L outside, closes toward -x).
Expected by hand: patch F ~ m g R / dz = 3.24 * 0.09 / 0.010 ~ 29 N; soft ~ m g R / wall ~ 99 N (soft clip -> 70);
contact normals with one upward 'lip' normal under the rim -> small F."""
import sys; sys.path.insert(0, 'pipeline')
import numpy as np
from franka_grasp import fmin_lp, pad_contacts, PAD_MU_T
a = np.array([1.0, 0, 0]); sd = {'L': -a, 'R': a}
con = []
for y in (-0.0055, 0.0055):
    for z in (-0.002, -0.012):
        con.append(('L', np.array([0.0915, y, z]), -a)); con.append(('R', np.array([0.0885, y, z]), a))
art = con + [('R', np.array([0.0885, 0.0, -0.001]), np.array([0, 0, 1.0]))]   # pad edge under the lip, normal up
Ws = [np.array([0, 0, 0.33 * 9.81])]
com = np.zeros(3)
print('contact normals, no lip contact  F_min %.2f' % fmin_lp(con, com, sd, Ws))
print('contact normals, with lip normal F_min %.2f' % fmin_lp(art, com, sd, Ws))
print('patch (pad normals), with lip    F_min %.2f' % fmin_lp(pad_contacts(art, sd, 'patch'), com, sd, Ws))
print('soft (centroid + torsion)        F_min %.2f' % fmin_lp(pad_contacts(art, sd, 'soft'), com, sd, Ws, PAD_MU_T))
print('one pad untouched -> patch       F_min', fmin_lp(pad_contacts([c for c in con if c[0] == 'L'], sd, 'patch'), com, sd, Ws))
