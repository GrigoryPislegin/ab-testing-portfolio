"""Three rules applied to identical cumulative paths within each scenario."""

from math import sqrt
from statistics import NormalDist

import numpy as np

DAYS, PER_ARM, REPS = 21, 1000, 1000


def evaluate(z: np.ndarray, days: list[int], alpha: float, users_per_day: int) -> dict:
    critical = NormalDist().inv_cdf(1 - alpha)
    looks = np.asarray(days)
    crossed = z[:, looks - 1] > critical
    won = crossed.any(axis=1)
    stop = np.where(won, looks[crossed.argmax(axis=1)], z.shape[1])
    rate = float(won.mean())
    return {
        "rate": rate,
        "wins": int(won.sum()),
        "users": float(stop.mean() * users_per_day),
        "mc_se": sqrt(rate * (1 - rate) / z.shape[0]),
        "cumulative": [
            int((won & (stop <= day)).sum()) for day in range(1, z.shape[1] + 1)
        ],
    }


def simulate(delta: float, seed: int) -> dict:
    rng = np.random.default_rng(seed)
    n = np.arange(1, DAYS + 1) * PER_ARM
    a = rng.binomial(PER_ARM, 0.10, (REPS, DAYS)).cumsum(axis=1)
    b = rng.binomial(PER_ARM, 0.10 + delta, (REPS, DAYS)).cumsum(axis=1)
    pooled = (a + b) / (2 * n)
    denom = np.sqrt(2 * n * pooled * (1 - pooled))
    z = np.divide(b - a, denom, out=np.zeros_like(denom), where=denom > 0)
    return {
        "fixed": evaluate(z, [DAYS], 0.05, 2 * PER_ARM),
        "daily": evaluate(z, list(range(1, DAYS + 1)), 0.05, 2 * PER_ARM),
        "planned": evaluate(z, [7, 14, 21], 0.05 / 3, 2 * PER_ARM),
    }


def run() -> dict:
    return {"reps": REPS, "null": simulate(0.0, 71), "lift": simulate(0.008, 72)}
