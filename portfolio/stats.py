"""Large-sample estimates. Differences follow the argument order B − A."""

from math import ceil, erfc, sqrt
from statistics import NormalDist

import numpy as np

Z = NormalDist().inv_cdf(0.975)


def interval(diff: float, se: float) -> dict:
    return {"diff": diff, "se": se, "lo": diff - Z * se, "hi": diff + Z * se}


def proportions(b: int, nb: int, a: int, na: int) -> dict:
    """Pooled z test under H0, unpooled Wald interval for the risk difference."""
    if not (0 <= b <= nb and 0 <= a <= na and min(na, nb) > 0):
        raise ValueError("Invalid binomial counts")
    pb, pa = b / nb, a / na
    pooled = (a + b) / (na + nb)
    null_se = sqrt(pooled * (1 - pooled) * (1 / na + 1 / nb))
    se = sqrt(pb * (1 - pb) / nb + pa * (1 - pa) / na)
    p = erfc(abs(pb - pa) / (sqrt(2) * null_se)) if null_se else 1.0
    return {**interval(pb - pa, se), "p": p}


def means(b: np.ndarray, a: np.ndarray) -> dict:
    se = sqrt(b.var(ddof=1) / b.size + a.var(ddof=1) / a.size)
    return interval(float(b.mean() - a.mean()), se)


def holm(values: list[float]) -> list[float]:
    adjusted = [0.0] * len(values)
    last = 0.0
    for rank, i in enumerate(sorted(range(len(values)), key=values.__getitem__)):
        last = max(last, min(1.0, values[i] * (len(values) - rank)))
        adjusted[i] = last
    return adjusted


def sample_size(base: float, mde: float, power: float = 0.8) -> int:
    """Per arm, equal allocation, two-sided alpha .05, normal approximation."""
    alt, mid = base + mde, base + mde / 2
    z_power = NormalDist().inv_cdf(power)
    return ceil(
        (
            (
                Z * sqrt(2 * mid * (1 - mid))
                + z_power * sqrt(base * (1 - base) + alt * (1 - alt))
            )
            / mde
        )
        ** 2
    )


def srm(n_a: int, n_b: int) -> float:
    """Pearson goodness of fit against 50/50, one degree of freedom."""
    return erfc(abs(n_a - n_b) / sqrt(2 * (n_a + n_b)))
