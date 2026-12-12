"""Plan before drawing outcomes, then apply the same analysis to every entrant."""

import sqlite3
from contextlib import closing
from math import ceil, sqrt
from pathlib import Path
from statistics import NormalDist

import numpy as np

from portfolio.stats import Z, proportions, sample_size, srm

BASE, MDE, MAX_HARM = 0.32, 0.012, 0.004
DAY = 86400
SCHEMA = """
CREATE TABLE assignments(user_id INTEGER PRIMARY KEY, arm TEXT NOT NULL);
CREATE TABLE events(user_id INTEGER, event TEXT, ts INTEGER);
CREATE INDEX events_by_user ON events(user_id, ts);
"""
METRICS = Path(__file__).with_name("metrics.sql").read_text(encoding="utf-8")


def plan() -> dict:
    primary = sample_size(BASE, MDE)
    # 80% power at zero harm and 2.5% baseline, upper end of a two-sided 95% CI.
    cancel = ceil(2 * 0.025 * 0.975 * ((Z + NormalDist().inv_cdf(0.8)) / MAX_HARM) ** 2)
    return {
        "payment_per_arm": primary,
        "guardrail_per_arm": cancel,
        "total": 2 * max(primary, cancel),
    }


def split(rng: np.random.Generator, n: int) -> np.ndarray:
    return rng.random(n) < 0.5


def aa(reps: int = 1000) -> dict:
    rng = np.random.default_rng(411)
    rejections = mismatches = 0
    for _ in range(reps):
        b = split(rng, 10000)
        y = rng.random(b.size) < BASE
        nb, na = int(b.sum()), int((~b).sum())
        p = proportions(int(y[b].sum()), nb, int(y[~b].sum()), na)["p"]
        rejections += p < 0.05
        mismatches += srm(na, nb) < 0.001
    return {
        "reps": reps,
        "rejections": rejections,
        "srm_alerts": mismatches,
        "null_mc_se": sqrt(0.05 * 0.95 / reps),
    }


def simulate(db: sqlite3.Connection, n: int) -> None:
    rng = np.random.default_rng(412)
    b = split(rng, n)
    start = rng.integers(0, 14 * DAY, n)
    u = rng.random(n)
    paid = u < BASE + b * 0.016
    late = (u >= 0.90) & (u < 0.92)
    delay = rng.integers(1, DAY, n) + late * DAY
    cancelled = rng.random(n) < 0.073
    wait = rng.integers(1, 4 * DAY, n)
    db.executescript(SCHEMA)
    db.executemany(
        "INSERT INTO assignments VALUES (?,?)",
        ((i, "B" if flag else "A") for i, flag in enumerate(b)),
    )
    rows = []
    for i, t in enumerate(start.tolist()):
        rows.append((i, "checkout", t))
        if i % 8 == 0:
            rows.append((i, "checkout", t + 60))
        if paid[i] or late[i]:
            payment = t + int(delay[i])
            rows.append((i, "paid", payment))
            if i % 20 == 0:
                rows.append((i, "paid", payment))
            if cancelled[i]:
                rows.append((i, "cancel", payment + int(wait[i])))
    db.executemany("INSERT INTO events VALUES (?,?,?)", rows)


def decide(srm_p: float, lift: float, lower: float, harm_upper: float) -> bool:
    return srm_p >= 0.001 and lift >= MDE and lower > 0 and harm_upper < MAX_HARM


def export_database(path: Path) -> None:
    """Save a separate copy for hands-on SQL exploration without overwriting files."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=False)
    with closing(sqlite3.connect(path)) as db, db:
        simulate(db, plan()["total"])


def run() -> dict:
    design = plan()
    calibration = aa()
    with closing(sqlite3.connect(":memory:")) as db:
        simulate(db, design["total"])
        a, b = db.execute(METRICS, {"as_of": 21 * DAY}).fetchall()
        events = db.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    if a[1] + b[1] != design["total"]:
        raise ValueError("Incomplete follow-up or missing assignments")
    p = srm(a[1], b[1])
    pay, cancel = (proportions(b[i], b[1], a[i], a[1]) for i in [2, 3])
    return {
        "design": design,
        "aa": calibration,
        "events": events,
        "arms": {x[0]: {"n": x[1], "paid": x[2], "cancelled": x[3]} for x in (a, b)},
        "srm_p": p,
        "payment": pay,
        "cancel": cancel,
        "launch": decide(p, pay["diff"], pay["lo"], cancel["hi"]),
    }
