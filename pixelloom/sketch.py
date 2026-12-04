"""Эскиз символами -> спрайт: форму задаёт человек, тон считает библиотека.

Сетка из символов: каждый символ - зона, "." - пусто. Человек рисует форму
буквами, библиотека строит по зонам цветовые шкалы и заливает холст.

Проверять форму надо ДО раскраски: measure() даёт пропорции и заполнение
раньше, чем появятся первые пиксели.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .canvas import TRANSPARENT, Canvas
from .palette import Palette, hex_to_rgb

EMPTY = "."


@dataclass(frozen=True)
class Zone:
    """Зона эскиза: базовый цвет и сколько ступеней светлоты у него будет."""

    base: str
    steps: int = 4


def load_grid(path: str | Path) -> np.ndarray:
    """Прочитать сетку символов из файла.

    Строки, начинающиеся с "#", - комментарии. Пробелы внутри строки
    игнорируются, "." означает пустую клетку.
    """
    rows: list[str] = []
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        line = "".join(line.split())
        if line:
            rows.append(line)
    if not rows:
        return np.empty((0, 0), dtype="<U1")
    width = max(len(r) for r in rows)
    padded = [r.ljust(width, EMPTY) for r in rows]
    return np.array([list(r) for r in padded], dtype="<U1")


def _shades(base: str, steps: int) -> list[str]:
    """От базового цвета - ступени светлоты: от тёмного к светлому."""
    if steps < 1:
        raise ValueError("zone needs at least one step")
    r, g, b = hex_to_rgb(base)
    out: list[str] = []
    for i in range(steps):
        if steps == 1:
            factor = 1.0
        else:
            t = i / (steps - 1)
            factor = 0.55 + t if t < 0.5 else 1.0 + (t - 0.5) * 0.9
        out.append(
            "#%02x%02x%02x"
            % tuple(min(255, max(0, int(round(c * factor)))) for c in (r, g, b))
        )
    return out


def render(path: str | Path, zones: dict[str, Zone]) -> Canvas:
    """Залить эскиз: каждая зона получает свою шкалу, символы - свой тон."""
    grid = load_grid(path)

    used = {str(ch) for row in grid for ch in row if str(ch) != EMPTY}
    unknown = sorted(used - set(zones))
    if unknown:
        raise KeyError(f"unknown sketch symbol: {unknown[0]}")

    colors: list[str] = []
    labels: list[str] = []
    ramps: dict[str, list[int]] = {}
    for label, zone in zones.items():
        indices: list[int] = []
        for step, hex_value in enumerate(_shades(zone.base, zone.steps)):
            colors.append(hex_value)
            labels.append(f"{label}{step}")
            indices.append(len(colors) - 1)
        ramps[label] = indices

    palette = Palette.from_hex("sketch", colors, labels, ramps)
    height, width = grid.shape
    canvas = Canvas(width, height, palette)

    for y in range(height):
        for x in range(width):
            symbol = str(grid[y, x])
            if symbol == EMPTY:
                continue
            ramp = ramps[symbol]
            canvas.data[y, x] = ramp[len(ramp) // 2]

    return canvas


def measure(grid: np.ndarray, body: tuple[str, ...] | str = ()) -> dict:
    """Пропорции тела по символам: рамка, размер и насколько она заполнена."""
    if isinstance(body, str):
        body = (body,)
    cells = [
        (y, x)
        for y in range(grid.shape[0])
        for x in range(grid.shape[1])
        if str(grid[y, x]) in body
    ]
    if not cells:
        return {"height": 0, "width": 0, "support": 0.0}

    ys = [y for y, _ in cells]
    xs = [x for _, x in cells]
    height = max(ys) - min(ys) + 1
    width = max(xs) - min(xs) + 1
    support = len(cells) / float(height * width)
    return {"height": height, "width": width, "support": support}
