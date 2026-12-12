"""Run one case or rebuild the complete portfolio."""

import argparse
import json
from pathlib import Path

from cases.checkout import analysis as checkout
from cases.cuped import analysis as cuped
from cases.hillstrom import analysis as hillstrom
from cases.matching import analysis as matching
from cases.stopping import analysis as stopping

ROOT = Path(__file__).resolve().parents[1]
CASES = {
    "hillstrom": hillstrom,
    "checkout": checkout,
    "cuped": cuped,
    "stopping": stopping,
    "matching": matching,
}


def stable_numbers(value: object) -> object:
    """Ignore insignificant platform-dependent floating-point noise in saved JSON."""
    if isinstance(value, float):
        return float(f"{value:.9g}")
    if isinstance(value, dict):
        return {key: stable_numbers(item) for key, item in value.items()}
    if isinstance(value, list):
        return [stable_numbers(item) for item in value]
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["all", *CASES], nargs="?", default="all")
    parser.add_argument(
        "--fetch", action="store_true", help="Download and verify Hillstrom"
    )
    parser.add_argument(
        "--export-db", action="store_true", help="Create data/checkout.sqlite"
    )
    args = parser.parse_args()
    cases = CASES if args.case == "all" else {args.case: CASES[args.case]}
    if "hillstrom" in cases:
        if args.fetch:
            hillstrom.fetch()
        if not hillstrom.DATA.exists():
            parser.error("Missing Hillstrom archive. Run with --fetch first.")
    if args.export_db:
        if "checkout" not in cases:
            parser.error("--export-db requires checkout or all")
        checkout.export_database(ROOT / "data" / "checkout.sqlite")
    results = {}
    for name, case in cases.items():
        results[name] = case.run()
        folder = ROOT / "cases" / name
        payload = json.dumps(stable_numbers(results[name]), indent=2, allow_nan=False)
        (folder / "results.json").write_text(payload + "\n", encoding="utf-8")
        print(f"cases/{name}/results.json")
    from portfolio.graphics import draw

    for name, result in results.items():
        (ROOT / "cases" / name / "figure.svg").write_text(
            draw(name, result), encoding="utf-8"
        )
    if args.case == "all":
        from portfolio.report import build

        build(ROOT, results)


if __name__ == "__main__":
    main()
