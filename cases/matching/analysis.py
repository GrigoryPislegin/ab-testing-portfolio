"""ATT on common support. Treatment and outcome use distinct random draws."""

import numpy as np


def sigmoid(z: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-z))


def logits(features: np.ndarray, treated: np.ndarray) -> np.ndarray:
    """Unpenalized logistic maximum likelihood via Newton iterations."""
    x = np.column_stack((np.ones(len(treated)), features))
    beta = np.zeros(x.shape[1])
    for _ in range(50):
        p = sigmoid(x @ beta)
        information = x.T @ ((p * (1 - p))[:, None] * x)
        step = np.linalg.solve(information, x.T @ (treated - p))
        beta += step
        if np.max(np.abs(step)) < 1e-8:
            return x @ beta
    raise RuntimeError("Logistic regression failed to converge")


def match(
    score: np.ndarray, treated: np.ndarray, caliper: float
) -> tuple[np.ndarray, np.ndarray]:
    """1:1 nearest logit with replacement, inside the range of controls."""
    controls = np.flatnonzero(~treated)
    controls = controls[np.argsort(score[controls], kind="stable")]
    support = score[controls]
    selected = np.flatnonzero(treated & (score >= support[0]) & (score <= support[-1]))
    x = score[selected]
    right = np.searchsorted(support, x)
    left = np.maximum(0, right - 1)
    nearest = np.where(x - support[left] <= support[right] - x, left, right)
    keep = np.abs(x - support[nearest]) <= caliper
    return selected[keep], controls[nearest[keep]]


def experiment(hidden: bool) -> dict:
    rng = np.random.default_rng(815)
    n = 80000
    days = rng.integers(1, 181, n)
    orders = 1 + rng.poisson(2.4 + (180 - days) / 80)
    spend = rng.gamma(orders * 3, 25)
    history = np.column_stack((days, orders, spend))
    x = (history - history.mean(axis=0)) / history.std(axis=0)
    u = rng.normal(size=n)
    log_odds = -1.0 + x @ np.array([0.75, -0.25, -0.15]) + 0.9 * u * hidden
    treated = rng.random(n) < sigmoid(log_odds)
    estimated = logits(x, treated)
    caliper = float(0.2 * estimated.std(ddof=1))
    ti, ci = match(estimated, treated, caliper)
    # Frozen matching design. Outcomes are generated only after pairs are fixed.
    p0 = 0.05 + 0.75 * sigmoid(
        -0.45 + x @ np.array([-0.7, 0.3, 0.2]) - 1.1 * u * hidden
    )
    effect = 0.04
    y = rng.random(n) < p0 + effect * treated
    sd = np.sqrt(
        (history[treated].var(axis=0, ddof=1) + history[~treated].var(axis=0, ddof=1))
        / 2
    )
    before = (history[treated].mean(axis=0) - history[~treated].mean(axis=0)) / sd
    after = (history[ti].mean(axis=0) - history[ci].mean(axis=0)) / sd
    counts = np.bincount(ci, minlength=n)
    return {
        "n": n,
        "treated": int(treated.sum()),
        "matched": len(ti),
        "caliper": caliper,
        "distinct_controls": int((counts > 0).sum()),
        "max_reuse": int(counts.max()),
        "control_ess": float(counts.sum() ** 2 / (counts @ counts)),
        "raw": float(y[treated].mean() - y[~treated].mean()),
        "matched_diff": float(y[ti].mean() - y[ci].mean()),
        "truth": effect,
        "matched_rates": [float(y[ti].mean()), float(y[ci].mean())],
        "smd_before": before.tolist(),
        "smd_after": after.tolist(),
    }


def run() -> dict:
    return {"observed": experiment(False), "hidden": experiment(True)}
