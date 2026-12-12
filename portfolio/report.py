"""Compile one offline file from the public notes, local figures and results."""

import json
from html import escape
from pathlib import Path

from markdown_it import MarkdownIt

from cases.checkout.analysis import MAX_HARM, MDE

REPO = "https://github.com/GrigoryPislegin/ab-testing-portfolio"
LABELS = {
    "hillstrom": (
        "Рассылки",
        "Реальный эксперимент · 64 000 клиентов",
        "Дополнительных покупателей на 1 000 клиентов",
    ),
    "checkout": ("Чекаут", "Симуляция · 47 904 участника", "Рост доли оплат"),
    "cuped": ("CUPED", "Симуляция · два сценария", "Экономия трафика при r ≈ 0,69"),
    "stopping": (
        "Остановка",
        "Симуляция · 2 000 траекторий",
        "Ложные победы при ежедневной проверке",
    ),
    "matching": (
        "Промокоды",
        "Наблюдательная модель · симуляция",
        "Оценка после подбора пар",
    ),
}


def headlines(results: dict) -> dict:
    return {
        "hillstrom": f"+{1000 * results['hillstrom']['comparisons'][0]['cr']['diff']:.1f}",
        "checkout": f"+{100 * results['checkout']['payment']['diff']:.2f} п. п.",
        "cuped": f"{100 * results['cuped']['strong']['methods']['cuped']['saving']:.0f}%",
        "stopping": f"{100 * results['stopping']['null']['daily']['rate']:.1f}%",
        "matching": f"+{100 * results['matching']['observed']['matched_diff']:.2f} п. п.",
    }


def interactive_data(results: dict) -> dict:
    scenarios = results["matching"]
    checkout = results["checkout"]
    return {
        "checkout": {
            "launch": checkout["launch"],
            "minimum": round(100 * MDE, 8),
            "limit": round(100 * MAX_HARM, 8),
            "estimate": round(100 * checkout["payment"]["diff"], 8),
            "lower": round(100 * checkout["payment"]["lo"], 8),
            "upper_harm": round(100 * checkout["cancel"]["hi"], 8),
        },
        "cuped": {
            key: {
                "n": scenario["n"],
                **{
                    method: round(r["saving"], 9)
                    for method, r in scenario["methods"].items()
                },
            }
            for key, scenario in results["cuped"].items()
        },
        "mail": [
            [round(row["arpu"][k], 12) for k in ("diff", "family_lo", "family_hi")]
            for row in results["hillstrom"]["comparisons"][:2]
        ],
        "stops": [
            results["stopping"]["null"][key]["cumulative"]
            for key in ("fixed", "planned", "daily")
        ],
        "psm": {
            k: [
                round(100 * r["matched_diff"], 3),
                round(max(map(abs, r["smd_after"])), 5),
            ]
            for k, r in scenarios.items()
        },
    }


def build(root: Path, results: dict) -> None:
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    nav, sections = [], []
    template = (root / "report" / "template.html").read_text(encoding="utf-8")
    metrics = headlines(results)
    for i, (key, (name, source, legend)) in enumerate(LABELS.items(), 1):
        folder = root / "cases" / key
        note = (folder / "README.md").read_text(encoding="utf-8").split("\n---\n")[0]
        heading, intro, _, body = note.split("\n\n", 3)
        body = md.render(body).replace(
            "<table>", '<div class="scroll" tabindex="0"><table>'
        )
        body = body.replace("</table>", "</table></div>")
        svg = (folder / "figure.svg").read_text(encoding="utf-8")
        widget = root / "report" / f"{key}.html"
        controls = widget.read_text(encoding="utf-8") if widget.is_file() else ""
        nav.append(f'<a href="#{key}"><span>0{i}</span> {name}</a>')
        sections.append(f"""
        <article id="{key}">
          <div class="lead">
            <div><p class="eyebrow">{source}</p>
            <h1>{escape(heading.removeprefix("# "))}</h1>{md.render(intro)}</div>
            <aside><b>{metrics[key].replace(".", ",")}</b>{legend}</aside>
          </div>
          <div class="figure scroll" tabindex="0">{svg}</div>
          {controls}
          <div class="body">{body}</div>
          <footer><a href="{REPO}/tree/main/cases/{key}">Код, методика и результаты на GitHub ↗</a>
          <a href="#top" class="up">Наверх ↑</a></footer>
        </article>""")
    page = template.replace("{{nav}}", "".join(nav)).replace(
        "{{sections}}", "".join(sections)
    )
    page = page.replace(
        "{{data}}", json.dumps(interactive_data(results), allow_nan=False)
    )
    page = "\n".join(line.rstrip() for line in page.splitlines()) + "\n"
    (root / "portfolio.html").write_text(page, encoding="utf-8")
    print("portfolio.html")
