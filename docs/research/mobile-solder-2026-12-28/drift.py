"""Drift while the camera is blind: python3 drift.py [-v] <run dirs>    (reads the truth: scoring only)
belief   how far the believed place is off, so many seconds after the last picture that was used, against the last second well seen
air      pauses with the iron lifted: greatest distance of the real tip from the spot where it goes on soldering afterwards; its greatest speed; the hardest push at the arm's foot
metal    greatest distance of the iron from the seam while it touches the metal"""
import sys

import numpy as np

AFTER = [.5, 1, 2, 3, 4]


def seen(Z):
    return Z['trust'][:, 0] & (Z['usable'] > .3)


def wrong(Z):
    """mm, 50 Hz: believed minus true place of the foot, against the median of the last 60 well seen steps (1.2 s) up to half a second ago."""
    t, E, q, see = Z['t'], Z['est'], Z['est'][:, 2] - Z['turn'], seen(Z)
    a = -np.median(q[(t > 8) & see])
    d = E[:, :2] @ np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]).T - Z['base'][:, :2]
    g = np.nonzero(see)[0]
    med = np.array([np.median(d[g[max(0, j - 60):j + 1]], 0) for j in range(0, len(g), 5)])
    k = np.searchsorted(g[::5], np.arange(len(t)) - 25, side='right') - 1
    return 1000 * (d - med[np.maximum(k, 0)])


def blind(Z):
    """[(seconds after the last used picture, mm wrong)], longest blind stretch"""
    see, w, out, i, T = seen(Z), np.hypot(*wrong(Z).T), [], 0, 0.0
    while i < len(see):
        j = i
        while j + 1 < len(see) and see[j + 1] == see[i]:
            j += 1
        if not see[i] and Z['t'][i] > 8:                                # "seen" means a picture in the last 0.25 s
            T = max(T, (j - i) * .02 + .25)
            out += [(x, w[i + int(round((x - .25) * 50))]) for x in AFTER if i + int(round((x - .25) * 50)) <= j]
        i = j + 1
    return out, T


def pauses(Z):
    """[(start, length, strayed mm, mm/s, m/s2)] of all pauses after which it solders again"""
    t, st, tip, h, out, i = Z['t'], Z['state'], 1000 * Z['tip'][:, :2], np.isin(Z['state'], ['hold', 'back']), [], 0
    while i < len(t):
        j = i
        while j + 1 < len(t) and h[j + 1] == h[i]:
            j += 1
        if h[i] and j + 1 < len(t) and st[j + 1] == 'solder' and j - i > 3:
            a = min(i + 15, j)                                         # the first 0.3 s: lifting, and back to before the spot
            v = np.hypot(*np.gradient(tip[max(0, i - 2):j + 1], axis=0).T) * 50
            out.append((t[i], t[j] - t[i], np.hypot(*(tip[a:j + 1] - tip[j]).T).max(), np.percentile(v, 99.5), Z['jolt'][a:j + 1].max()))
        i = j + 1
    return out


if __name__ == '__main__':
    B, P, M, T = [], [], [], 0
    for f in [a for a in sys.argv[1:] if a != '-v']:
        Z = np.load(f.rstrip('/') + '/run.npz')
        b, x = blind(Z)
        p = pauses(Z)
        B, P, T = B + b, P + p, max(T, x)
        M.append(1000 * Z['err'][Z['work']].max())
        if '-v' in sys.argv:
            print(f"{f[-12:]:>12}: on the metal up to {M[-1]:.1f} mm; strayed over 8 mm: " + (', '.join(f'{r[2]:.0f} mm at {r[0]:.0f} s ({r[3]:.0f} mm/s)' for r in p if r[2] > 8) or 'never'))
    B, P = np.array(B), np.array(P)
    print('belief, rms (worst) mm:', '  '.join(f'after {x:g} s {np.sqrt((e ** 2).mean()):.1f} ({e.max():.1f}), {len(e)}x' for x in AFTER for e in [B[B[:, 0] == x, 1]] if len(e)), f' longest blind {T:.1f} s')
    s = P[:, 2]
    print(f'air: {len(P)} pauses, strayed median {np.median(s):.1f}, 95 % {np.percentile(s, 95):.1f}, worst {s.max():.1f} mm; over 10 mm {(s > 10).sum()}, over 20 mm {(s > 20).sum()}; fastest {P[:, 3].max():.0f} mm/s, 95 % {np.percentile(P[:, 3], 95):.0f}; foot {P[:, 4].max():.1f} m/s2')
    print(f"metal: up to {max(M):.1f} mm")
