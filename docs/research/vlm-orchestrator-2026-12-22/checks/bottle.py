"""The goal of the bottle as the camera sees it (from the task text; written by hand, not by a model): something as tall as the bottle stands on the
coaster, and the cube is somewhere else."""
import numpy as np


def check(r, sc, first):
    cube = next((p for p in first.all('block') if p.on is not None), None)
    at = np.asarray(cube.on.center if cube is not None else [0.25, 0.0], float)[:2]
    P = sc.P_all[np.linalg.norm(sc.P_all[:, :2] - at, axis=1) < 0.035]
    if (P[:, 2] > 0.075).sum() < 30:
        return 'bottle_not_standing'
    body = P[(P[:, 2] > 0.03) & (P[:, 2] < 0.07)]
    return 'bottle_off_centre' if len(body) and np.linalg.norm((body[:, :2].min(0) + body[:, :2].max(0)) / 2 - at) > 0.012 else None
