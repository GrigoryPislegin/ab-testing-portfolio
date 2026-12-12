"""Small dependency-free SVG figures shared by GitHub and the offline report."""

from html import escape

from cases.checkout.analysis import MAX_HARM, MDE

INK, MUTED, GRID = "#18273b", "#50627a", "#dce3ed"
BLUE, RUST, TEAL = "#244abe", "#b64119", "#087467"


def num(value: float, digits: int = 2, sign: bool = False) -> str:
    return (
        format(value, f"{'+' if sign else ''}.{digits}f")
        .replace(".", ",")
        .replace("-", "−")
    )


def text(
    x: float,
    y: float,
    label: str,
    size: int = 17,
    color: str = INK,
    anchor: str = "start",
    bold: bool = False,
) -> str:
    return (
        f'<text x="{x:.2f}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
        f'font-weight="{700 if bold else 400}" fill="{color}">{escape(label)}</text>'
    )


def line(
    x: float, y: float, end: float, v: float, color: str = GRID, width: int = 1
) -> str:
    return (
        f'<line x1="{x:.2f}" y1="{y:.2f}" x2="{end:.2f}" y2="{v:.2f}" '
        f'stroke="{color}" stroke-width="{width}" stroke-linecap="round"/>'
    )


def point(x: float, y: float, color: str, radius: int = 7) -> str:
    return f'<circle cx="{x:.2f}" cy="{y}" r="{radius}" fill="{color}" stroke="white" stroke-width="2"/>'


def scale(value: float, low: float, high: float) -> float:
    return 222 + (value - low) / (high - low) * 442


def axes(parts: list, ticks: list, bottom: int, digits: int) -> None:
    for t in ticks:
        x = scale(t, ticks[0], ticks[-1])
        parts.append(line(x, 81, x, bottom, GRID if t else "#9aabbe", 1 if t else 2))
        parts.append(text(x, bottom + 24, num(t, digits), 15, MUTED, "middle"))


def band(x: float, y: int, left: float, right: float, color: str) -> list[str]:
    return [
        line(left, y, right, y, color, 3),
        point(x, y, color),
        line(left, y - 6, left, y + 6, color, 2),
        line(right, y - 6, right, y + 6, color, 2),
    ]


def email_dashboard(data: dict) -> list[str]:
    """Conversion has a different denominator and scale from incremental revenue."""
    groups = data["groups"]
    count = sum(r["n"] for r in groups.values())
    buyers = sum(r["buyers"] for r in groups.values())
    summary = f"{count:,} клиентов   ·   {buyers} покупателей".replace(",", " ")
    parts = [
        '<rect width="850" height="66" rx="14" fill="#16263b"/>',
        '<rect y="38" width="850" height="28" fill="#16263b"/>',
        text(26, 42, "Конверсия в покупку за 14 дней", 23, "white", bold=True),
        text(824, 41, summary, 16, "#dce8ff", "end"),
    ]
    names = [
        ("men", "Мужской ассортимент"),
        ("women", "Женский ассортимент"),
        ("control", "Без письма"),
    ]
    maximum = max(r["cr"] for r in groups.values())
    for i, (key, name) in enumerate(names):
        y = 100 + 42 * i
        row = groups[key]
        color = (BLUE, "#6384de", MUTED)[i]
        parts += [
            text(26, y + 6, name),
            line(238, y, 578, y, "#eff3f9", 14),
            line(238, y, 238 + 340 * row["cr"] / maximum, y, color, 14),
            text(690, y + 6, num(row["cr"] * 100, 3) + "%", 19, INK, "end", True),
            text(
                824,
                y + 6,
                f"{row['buyers']} из {row['n']:,}".replace(",", " "),
                15,
                MUTED,
                "end",
            ),
        ]

    parts += [
        line(26, 217, 824, 217),
        text(26, 253, "Разница выручки на клиента, $", 22, bold=True),
        text(824, 252, "Одновременные 95% ДИ Бонферрони", 16, MUTED, "end"),
    ]

    def pos(value: float) -> float:
        return 234 + (value + 0.3) * 230

    for tick in [-0.3, 0, 0.3, 0.6, 0.9, 1.2]:
        x = pos(tick)
        parts += [
            line(x, 271, x, 415, GRID if tick else "#8597b0", 1 if tick else 2),
            text(x, 438, num(tick, 1), 15, MUTED, "middle"),
        ]
    pairs = ["Мужское − контроль", "Женское − контроль", "Мужское − женское"]
    for i, (label, row) in enumerate(zip(pairs, data["comparisons"], strict=True)):
        rev = row["arpu"]
        diff, lo, hi = (rev[k] for k in ("diff", "family_lo", "family_hi"))
        color = RUST if lo <= 0 <= hi else BLUE
        y = 294 + 49 * i
        parts += [
            text(26, y + 6, label),
            *band(pos(diff), y, pos(lo), pos(hi), color),
            text(674, y + 6, num(diff, 3, True), 18, color, "end", True),
            text(
                824,
                y + 5,
                f"[{num(lo, 3, True)} … {num(hi, 3, True)}]",
                14,
                MUTED,
                "end",
            ),
        ]
    return parts


def draw(case: str, data: dict) -> str:
    parts = []
    height = 306
    if case == "hillstrom":
        height = 455
        title = "Конверсия и разница выручки в эксперименте Hillstrom"
        note = "Для прямого сравнения писем интервал выручки включает ноль."
        parts = email_dashboard(data)
    elif case == "checkout":
        height = 292
        title = "Гостевой чекаут против обязательной регистрации"
        note = "Изменение в процентных пунктах. Точки показывают оценку эффекта, отрезки — 95% интервалы."
        axes(parts, [-0.5, 0, 0.5, 1, 1.5, 2, 2.5], 247, 1)
        rows = [
            ("Оплата за сутки", data["payment"], MDE, "Цель"),
            ("Отмена за неделю", data["cancel"], MAX_HARM, "Предел"),
        ]
        for i, (name, value, threshold, tag) in enumerate(rows):
            y = 130 + i * 85
            x, left, right, cutoff = (
                scale(100 * v, -0.5, 2.5)
                for v in (value["diff"], value["lo"], value["hi"], threshold)
            )
            parts += [
                text(24, y + 5, name),
                line(cutoff, y - 18, cutoff, y + 18, RUST, 3),
                text(
                    cutoff,
                    y - 26,
                    tag + " " + num(100 * threshold, 2, True),
                    15,
                    RUST,
                    "middle",
                    True,
                ),
                *band(x, y, left, right, BLUE),
                text(
                    821,
                    y + 6,
                    num(100 * value["diff"], 2, True) + " п. п.",
                    18,
                    INK,
                    "end",
                    True,
                ),
            ]
    elif case == "cuped":
        title = "Ширина 95% интервала для разницы выручки"
        note = "Синий — сильная связь с прошлыми тратами. Серый — слабая. Оба сценария по 60 000 клиентов, у. е."
        axes(parts, [0, 2, 4, 6, 8, 10], 261, 0)
        for i, (key, label) in enumerate(
            [
                ("raw", "Без коррекции"),
                ("cuped", "CUPED"),
                ("strata", "Постстратификация"),
            ]
        ):
            y = 110 + i * 60
            parts.append(text(24, y + 6, label))
            for j, (scenario, color) in enumerate([("strong", BLUE), ("weak", MUTED)]):
                width = data[scenario]["methods"][key]["width"]
                yy = y - 10 + j * 21
                parts += [
                    line(222, yy, scale(width, 0, 10), yy, color, 9),
                    text(800, yy + 5, num(width), 16, color, "end", True),
                ]
    elif case == "stopping":
        title = "Ложные победы к каждому дню теста"
        note = "Из 1 000 симуляций без эффекта. Накопленное число сигналов для каждого правила, горизонт 21 день."
        height = 352
        for t in [0, 50, 100, 150, 200, 250]:
            y = 285 - t * 0.8
            parts += [line(70, y, 620, y), text(57, y + 5, str(t), 15, MUTED, "end")]
        for day in [1, 7, 14, 21]:
            parts.append(
                text(70 + 27.5 * (day - 1), 313, f"{day} д.", 15, MUTED, "middle")
            )
        for key, name, color, k in [
            ("daily", "Ежедневно", RUST, 0),
            ("fixed", "В конце", BLUE, 1),
            ("planned", "Три раза", TEAL, 2),
        ]:
            row = data["null"][key]
            # A win becomes observable only at the end of a scheduled day.
            steps = " ".join(
                f"H{70 + 27.5 * i} V{285 - v * 0.8:.2f}"
                for i, v in enumerate(row["cumulative"])
            )
            parts += [
                f'<path d="M70 285 {steps}" fill="none" stroke="{color}" stroke-width="3"/>',
                point(620, 285 - row["wins"] * 0.8, color, 5),
                text(660, 119 + 66 * k, name, 16, color),
                text(660, 145 + 66 * k, str(row["wins"]), 23, color, bold=True),
            ]
    else:
        height = 448
        title = "Баланс клиентов до и после подбора пар"
        note = "Модуль стандартизованной разницы средних. Оранжевый — до, синий — после. Ориентир баланса 0,1."
        axes(parts, [0, 0.2, 0.4, 0.6, 0.8, 1.0], 261, 1)
        x = scale(0.1, 0, 1)
        parts.append(line(x, 81, x, 261, MUTED, 1))
        obs = data["observed"]
        for i, label in enumerate(["Давность заказа", "Число заказов", "Сумма трат"]):
            y = 110 + 60 * i
            a, b = abs(obs["smd_before"][i]), abs(obs["smd_after"][i])
            u, v = scale(a, 0, 1), scale(b, 0, 1)
            parts += [
                text(24, y + 6, label),
                line(u, y, v, y, GRID, 4),
                point(u, y, RUST),
                point(v, y, BLUE),
                text(821, y + 5, f"{num(a, 3)} → {num(b, 3)}", 16, INK, "end"),
            ]
        parts += [
            line(24, 305, 821, 305),
            text(24, 338, "Эффект промокода, п. п.", 20, bold=True),
        ]
        for col, label in enumerate(["До подбора", "После подбора", "Задано"]):
            parts.append(text(485 + col * 165, 338, label, 16, MUTED, "end"))
        for j, (scenario, label) in enumerate(
            [("observed", "Все факторы известны"), ("hidden", "Скрыт риск оттока")]
        ):
            row = data[scenario]
            y = 380 + j * 40
            parts.append(text(24, y, label))
            for col, field in enumerate(["raw", "matched_diff", "truth"]):
                color = (RUST if row[field] < 0 else BLUE) if col == 1 else INK
                parts.append(
                    text(
                        485 + col * 165,
                        y,
                        num(100 * row[field], 2, True),
                        18,
                        color,
                        "end",
                        col == 1,
                    )
                )

    header = (
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" viewBox="0 0 850 {height}" '
        f'width="850" height="{height}" font-family="Arial, sans-serif"><title>{title}</title>'
        f'<desc>{note}</desc><rect width="850" height="{height}" rx="14" fill="#ffffff"/>'
    )
    return (
        "\n".join(
            [
                header,
                *(
                    []
                    if case == "hillstrom"
                    else [
                        text(24, 34, title, 22, bold=True),
                        text(24, 60, note, 14, MUTED),
                    ]
                ),
                *parts,
                "</svg>",
            ]
        )
        + "\n"
    )
