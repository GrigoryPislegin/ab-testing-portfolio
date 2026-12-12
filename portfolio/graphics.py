"""Small dependency-free SVG figures shared by GitHub and the offline report."""

from html import escape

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


def whiskers(parts: list, rows: list, ticks: list, suffix: str) -> None:
    axes(parts, ticks, 81 + 60 * len(rows), 1)
    for i, (name, value, low, high) in enumerate(rows):
        y = 110 + i * 60
        color = BLUE if low > 0 else RUST
        x, left, right = (scale(v, ticks[0], ticks[-1]) for v in (value, low, high))
        parts += [
            text(24, y + 6, name),
            line(left, y, right, y, color, 3),
            point(x, y, color),
            line(left, y - 6, left, y + 6, color, 2),
            line(right, y - 6, right, y + 6, color, 2),
            text(821, y + 6, num(value, 3, True) + suffix, 18, color, "end", True),
        ]


def draw(case: str, data: dict) -> str:
    parts = []
    height = 306
    if case == "hillstrom":
        title = "Дополнительная выручка на клиента, $"
        note = "Точки показывают разницу средних. Интервалы Бонферрони совместно покрывают три разницы с уровнем 95%."
        pairs = ["Муж. − контроль", "Жен. − контроль", "Муж. − жен."]
        rows = [
            (name, r["arpu"]["diff"], r["arpu"]["family_lo"], r["arpu"]["family_hi"])
            for name, r in zip(pairs, data["comparisons"], strict=True)
        ]
        whiskers(parts, rows, [-0.3, 0, 0.3, 0.6, 0.9, 1.2], " $")
    elif case == "checkout":
        height = 246
        title = "Гостевой чекаут против обязательной регистрации"
        note = "Разницы в процентных пунктах с 95% ДИ. Вертикальная черта внизу — предел роста отмен (+0,4 п. п.)."
        rows = [
            (label, r["diff"] * 100, r["lo"] * 100, r["hi"] * 100)
            for label, r in [
                ("Оплата за сутки", data["payment"]),
                ("Отмена за неделю", data["cancel"]),
            ]
        ]
        whiskers(parts, rows, [-0.5, 0, 0.5, 1, 1.5, 2, 2.5], " п. п.")
        x = scale(0.4, -0.5, 2.5)
        parts.append(line(x, 151, x, 189, RUST, 3))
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
            coords = " ".join(
                f"{70 + 27.5 * i},{285 - v * 0.8:.2f}"
                for i, v in enumerate(row["cumulative"])
            )
            parts += [
                f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="3"/>',
                point(620, 285 - row["wins"] * 0.8, color, 5),
                text(660, 119 + 66 * k, name, 16, color),
                text(660, 145 + 66 * k, str(row["wins"]), 23, color, bold=True),
            ]
    else:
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
    header = (
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" viewBox="0 0 850 {height}" '
        f'width="850" height="{height}" font-family="Arial, sans-serif"><title>{title}</title>'
        f'<desc>{note}</desc><rect width="850" height="{height}" rx="14" fill="#ffffff"/>'
    )
    return (
        "\n".join(
            [
                header,
                text(24, 34, title, 22, bold=True),
                text(24, 60, note, 14, MUTED),
                *parts,
                "</svg>",
            ]
        )
        + "\n"
    )
