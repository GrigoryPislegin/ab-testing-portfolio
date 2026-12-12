"""Three pre-specified comparisons of two e-mail campaigns and a holdout."""

import csv
import gzip
import ssl
from hashlib import sha256
from math import exp
from pathlib import Path
from statistics import NormalDist
from urllib.request import urlopen

import certifi
import numpy as np

from portfolio.stats import holm, means, proportions

URL = (
    "https://github.com/maks-sh/scikit-uplift-data/releases/download/"
    "hillstrom-v1/hillstorm_no_indices.csv.gz"
)
DIGEST = "bab6578f60db5d792f1c2372c502f029152a5249cf5ea84390f3b7f885d7234f"
DATA = Path(__file__).resolve().parents[2] / "data" / "hillstrom.csv.gz"
NAMES = {"No E-Mail": "control", "Mens E-Mail": "men", "Womens E-Mail": "women"}
PAIRS = [("men", "control"), ("women", "control"), ("men", "women")]


def verify(data: bytes) -> None:
    if sha256(data).hexdigest() != DIGEST:
        raise ValueError("Unexpected Hillstrom file. Verify the source and SHA-256.")


def fetch() -> None:
    if DATA.exists():
        verify(DATA.read_bytes())
        return
    # Some Python installations on macOS ship without a default CA bundle.
    context = ssl.create_default_context()
    context.load_verify_locations(cafile=certifi.where())
    with urlopen(URL, context=context, timeout=45) as response:
        raw = response.read()
    verify(raw)
    DATA.parent.mkdir(exist_ok=True)
    DATA.write_bytes(raw)


def run() -> dict:
    verify(DATA.read_bytes())
    payments = {arm: [] for arm in NAMES.values()}
    buyers = dict.fromkeys(payments, 0)
    with gzip.open(DATA, "rt", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            arm = NAMES[row["segment"]]
            converted, spend = int(row["conversion"]), float(row["spend"])
            if converted != int(spend > 0) or not np.isfinite(spend) or spend < 0:
                raise ValueError("Inconsistent spend and conversion")
            payments[arm].append(spend)
            buyers[arm] += converted

    revenue = {arm: np.array(values) for arm, values in payments.items()}
    n = {arm: len(values) for arm, values in payments.items()}
    if sum(n.values()) != 64000 or min(n.values()) == 0:
        raise ValueError("Missing or incomplete arm")
    expected = sum(n.values()) / 3
    chi2 = sum((count - expected) ** 2 / expected for count in n.values())
    groups = {
        arm: {
            "n": n[arm],
            "buyers": buyers[arm],
            "cr": buyers[arm] / n[arm],
            "arpu": float(y.mean()),
            "median": float(np.median(y)),
            "sd": float(y.std(ddof=1)),
            "max": float(y.max()),
        }
        for arm, y in revenue.items()
    }
    comparisons = []
    for b, a in PAIRS:
        cr = proportions(buyers[b], n[b], buyers[a], n[a])
        rev = means(revenue[b], revenue[a])
        radius = NormalDist().inv_cdf(1 - 0.05 / (2 * len(PAIRS))) * rev["se"]
        rev.update(family_lo=rev["diff"] - radius, family_hi=rev["diff"] + radius)
        row = {"b": b, "a": a, "cr": cr, "arpu": rev}
        if a == "control":
            row["break_even_at_40pct"] = rev["diff"] * 0.40
        comparisons.append(row)
    adjusted = holm([row["cr"]["p"] for row in comparisons])
    for row, p in zip(comparisons, adjusted, strict=True):
        row["cr"]["holm"] = p
    # For 3 groups chi-square has 2 df, with exact survival function exp(-x/2).
    return {"groups": groups, "srm_p": exp(-chi2 / 2), "comparisons": comparisons}
