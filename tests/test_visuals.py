"""Public figures and offline controls must agree with the stored estimates."""

import json
from pathlib import Path
from xml.etree import ElementTree

import pytest

from portfolio.graphics import draw
from portfolio.report import interactive_data

ROOT = Path(__file__).resolve().parents[1]
RESULTS = {
    file.parent.name: json.loads(file.read_text(encoding="utf-8"))
    for file in (ROOT / "cases").glob("*/results.json")
}


def test_hillstrom_shows_baseline_and_uncertainty() -> None:
    svg = draw("hillstrom", RESULTS["hillstrom"])
    labels = " ".join(ElementTree.fromstring(svg).itertext())
    for label in ("0,573%", "1,253%", "0,884%", "−0,037", "+0,728"):
        assert label in labels


def test_checkout_shows_both_decision_thresholds() -> None:
    svg = draw("checkout", RESULTS["checkout"])
    assert "+1,20" in svg and "+0,40" in svg


def test_scenarios_reflect_the_observed_data() -> None:
    data = interactive_data(RESULTS)
    checkout = data["checkout"]
    assert checkout["lower"] < checkout["minimum"] < checkout["estimate"]
    assert checkout["upper_harm"] < checkout["limit"]
    assert data["cuped"]["strong"]["cuped"] == pytest.approx(0.46998, abs=1e-5)
    assert abs(data["cuped"]["weak"]["cuped"]) < 0.001
