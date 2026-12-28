"""What a knock does to the tip: python3 after_knock.py <run dirs named by panel...>    (reads the truth: scoring only)"""
import sys
import warnings

import numpy as np

import scene
from shake import Shake
warnings.simplefilter('ignore')
big, last, air, lost, worst = [], [], [], [], []
for f in sys.argv[1:]:
    Z, l = np.load(f'{f}/run.npz'), int(f.rstrip('/').split('/')[-1])
    t, e, so, off = Z['t'], 1000 * Z['err'], Z['state'] == 'solder', Z['force'] < .4
    lost.append((off & so).sum() * .02)
    worst.append(e[so].max())
    for k in Shake(scene.build(l, shake=True)[0].compile(), l).knocks:
        i = (t >= k[0]) & (t < k[0] + 3)
        if i.sum() < 140 or not so[i].all():                                                     # only knocks while it solders
            continue
        over = np.nonzero(e[i] > 1)[0]                                                           # also counted while the tip is off the metal for a moment
        big.append(e[i].max())
        last.append(t[i][over[-1]] - k[0] if len(over) else 0.0)
        air.append((off[i]).sum() * .02)
big, last, air = np.array(big), np.array(last), np.array(air)
print(f'{len(big)} knocks while soldering: largest error after one median {np.median(big):.1f}, worst {big.max():.1f} mm; last time over 1 mm: median {np.median(last):.1f}, 90 % {np.percentile(last, 90):.1f}, longest {last.max():.1f} s after it; '
      f'tip lifted off the metal by {(air > 0).sum()} of them, longest {air.max():.2f} s. Whole runs: off the metal {sum(lost):.1f} s in all, largest error with those moments {max(worst):.1f} mm')
