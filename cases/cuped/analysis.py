"""Variance reduction using only purchase history before randomization."""

from math import sqrt

import numpy as np

from portfolio.stats import interval, means

TIERS = [0, 100, 250, 500, 1000, 2000]
LIFT = 0.025


def purchases(rng: np.random.Generator, activity: np.ndarray, weeks: int) -> np.ndarray:
    """Compound Poisson purchases with Gamma(4, 25) baskets, summed by user."""
    orders = rng.poisson(weeks * activity)
    return rng.gamma(orders * 4.0, 25.0)


def adjust(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, float]:
    centered = x - x.mean()
    variance = np.mean(centered**2)
    theta = float(np.mean(centered * (y - y.mean())) / variance) if variance else 0.0
    return y - theta * centered, theta


def stratify(x: np.ndarray, y: np.ndarray, b: np.ndarray) -> dict:
    """Post-stratification on fixed thresholds with pooled population weights."""
    tier = np.searchsorted(TIERS, x, side="left")
    diff = variance = 0.0
    for level in np.unique(tier):
        mask = tier == level
        yb, ya = y[mask & b], y[mask & ~b]
        if min(len(ya), len(yb)) < 2:
            raise ValueError("Stratum too small for a variance estimate")
        weight = mask.mean()
        result = means(yb, ya)
        diff += weight * result["diff"]
        variance += (weight * result["se"]) ** 2
    return interval(float(diff), sqrt(variance))


def experiment(rng: np.random.Generator, rho: float, n: int) -> dict:
    old, noise = rng.normal(size=(2, n))
    new = rho * old + sqrt(1 - rho**2) * noise
    x = purchases(rng, np.exp(0.9 * old - 0.405), 4)
    b = rng.random(n) < 0.5
    y = purchases(rng, np.exp(0.9 * new - 0.405), 2) * (1 + b * LIFT)
    corrected, theta = adjust(x, y)
    methods = {
        "raw": means(y[b], y[~b]),
        "cuped": means(corrected[b], corrected[~b]),
        "strata": stratify(x, y, b),
    }
    for result in methods.values():
        result["width"] = result["hi"] - result["lo"]
        result["saving"] = 1 - (result["se"] / methods["raw"]["se"]) ** 2
    return {
        "n": n,
        "correlation": float(np.corrcoef(x, y)[0, 1]),
        "theta": theta,
        "mean": float(y.mean()),
        "median": float(np.median(y)),
        "methods": methods,
    }


def run() -> dict:
    result = {}
    for name, rho, seed in [("strong", 0.97, 91), ("weak", 0.04, 92)]:
        rng = np.random.default_rng(seed)
        trial = experiment(rng, rho, 60000)
        # Independent replications check the variance ratio and the target effect.
        reps = [experiment(rng, rho, 20000)["methods"] for _ in range(100)]
        estimates = {
            key: np.array([r[key]["diff"] for r in reps]) for key in trial["methods"]
        }
        check = {}
        for key, values in estimates.items():
            check[key] = {
                "avg": float(values.mean()),
                "mean_width": float(np.mean([r[key]["width"] for r in reps])),
                "avg_saving": float(np.mean([r[key]["saving"] for r in reps])),
            }
        result[name] = {**trial, "repeated_100": check}
    return result
