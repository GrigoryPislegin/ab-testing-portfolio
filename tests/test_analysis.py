import sqlite3

import numpy as np
import pytest

from cases.checkout.analysis import METRICS, SCHEMA, decide
from cases.cuped.analysis import adjust
from cases.matching.analysis import match
from cases.stopping.analysis import evaluate
from portfolio.stats import holm, proportions, sample_size, srm


def test_holm_unsorted_monotone_and_capped() -> None:
    assert holm([0.04, 0.01, 0.011]) == pytest.approx([0.04, 0.03, 0.03])
    assert holm([0.8, 0.9]) == [1, 1]


def test_two_sided_difference_and_size() -> None:
    result = proportions(120, 1000, 100, 1000)
    assert result["diff"] == pytest.approx(0.02)
    assert result["p"] == pytest.approx(0.1529, abs=0.001)
    assert result["lo"] < 0 < result["hi"]
    assert sample_size(0.1, 0.01) == 14751
    assert srm(500, 500) == 1
    assert srm(600, 400) < 0.001


def test_decision_is_gated() -> None:
    assert decide(0.2, 0.019, 0.006, 0.002)
    assert not decide(0.0001, 0.019, 0.006, 0.002)
    assert not decide(0.2, 0.010, 0.006, 0.002)
    assert not decide(0.2, 0.019, -0.001, 0.002)
    assert not decide(0.2, 0.019, 0.006, 0.004)


def test_sql_first_entry_windows_duplicates_and_unpaid() -> None:
    db = sqlite3.connect(":memory:")
    db.executescript(SCHEMA)
    db.executemany("INSERT INTO assignments VALUES (?,?)", [(i, "A") for i in range(6)])
    rows = [(i, "checkout", 0) for i in range(5)] + [
        (0, "paid", 86400),
        (0, "paid", 86400),
        (0, "cancel", 604800),
        (1, "checkout", 100),
        (1, "paid", 86401),
        (1, "cancel", 604801),
        (2, "paid", -2),
        (2, "cancel", -1),
        (3, "paid", 20),
        (3, "cancel", 19),
        (5, "checkout", 1),
        (5, "paid", 2),
    ]
    db.executemany("INSERT INTO events VALUES (?,?,?)", rows)
    assert db.execute(METRICS, {"as_of": 604800}).fetchall() == [("A", 5, 2, 1)]


def test_cuped_constant_and_perfect_predictors() -> None:
    y = np.array([4.0, 2.0, 6.0, 8.0])
    assert adjust(np.ones(4), y)[0] == pytest.approx(y)
    corrected, theta = adjust(y / 2, y)
    assert theta == pytest.approx(2)
    assert corrected == pytest.approx(np.full(4, y.mean()))


def test_stop_first_crossing_only_on_planned_days() -> None:
    z = np.array([[3, 0, 0], [0, 3, 0], [0, 0, 0], [-4, 0, 3]])
    result = evaluate(z, [1, 3], 0.025, 100)
    assert result["rate"] == 0.5
    assert result["users"] == 250


def test_match_support_caliper_and_control_reuse() -> None:
    scores = np.array([0.0, 2.0, 0.1, 0.12, 1.0, 2.01])
    group = np.array([False, False, True, True, True, True])
    treated, controls = match(scores, group, 0.2)
    assert treated.tolist() == [2, 3]
    assert controls.tolist() == [0, 0]
