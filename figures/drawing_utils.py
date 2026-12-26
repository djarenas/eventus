"""
drawing_utils.py
Shapes and colors shared by the figures, so that they always match:
an event is a dot, an episode is a bar, an analysis period is a window.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

EVENTS, EPISODES, PERIODS = "#B4540A", "#0B6E8A", "#5B4B9A"
INK, SOFT, LINE = "#1F2933", "#52606D", "#9AA5B1"

_SANS = "Helvetica, Arial, Liberation Sans, sans-serif"
_MONO = "Menlo, Consolas, Liberation Mono, monospace"


class Drawing:
    """An SVG picture that is built one shape at a time."""

    def __init__(self, width: int, height: int, label: str) -> None:
        self._parts = [
            f"<svg xmlns='http://www.w3.org/2000/svg' role='img' "
            f"viewBox='0 0 {width} {height}' aria-label='{label}'>",
            "<defs>",
            *[self._arrow_head(c) for c in (EVENTS, EPISODES, SOFT)],
            "</defs>",
            f"<rect width='{width}' height='{height}' fill='white'/>",
        ]
        self._width = width

    @staticmethod
    def _arrow_head(color: str) -> str:
        return (
            f"<marker id='{color[1:]}' viewBox='0 0 10 10' refX='8.5' "
            f"refY='5' markerWidth='6' markerHeight='6' orient='auto'>"
            f"<path d='M0 0 L10 5 L0 10 z' fill='{color}'/></marker>"
        )

    # ── Words and boxes ───────────────────────────────────────────────────

    def text(
        self, x, y, words, size=16, color=INK, bold=False, anchor="start",
        font=_SANS,
    ) -> None:
        weight = "bold" if bold else "normal"
        self._parts.append(
            f"<text x='{x}' y='{y}' font-family='{font}' "
            f"font-size='{size}' fill='{color}' font-weight='{weight}' "
            f"text-anchor='{anchor}'>{words}</text>"
        )

    def code(self, x, y, words, size=15, color=INK, anchor="start") -> None:
        self.text(x, y, words, size, color, True, anchor, _MONO)

    def box(self, x, y, width, height, color, fill, line=2) -> None:
        self._parts.append(
            f"<rect x='{x}' y='{y}' width='{width}' height='{height}' "
            f"rx='10' fill='{fill}' stroke='{color}' stroke-width='{line}'/>"
        )

    def pill(self, middle, y, words) -> None:
        self._parts.append(
            f"<rect x='{middle - 65}' y='{y}' width='130' height='38' "
            f"rx='19' fill='white' stroke='{SOFT}' stroke-width='1.5'/>"
        )
        self.text(middle, y + 24, words, color=SOFT, anchor="middle")

    def arrow(self, path, color) -> None:
        self._parts.append(
            f"<path d='{path}' fill='none' stroke='{color}' "
            f"stroke-width='2.5' marker-end='url(#{color[1:]})'/>"
        )

    # ── Things in time ────────────────────────────────────────────────────

    def time_line(self, x1, x2, y) -> None:
        self._parts.append(
            f"<line x1='{x1}' y1='{y}' x2='{x2}' y2='{y}' "
            f"stroke='{LINE}' stroke-width='1.5'/>"
        )

    def event(self, x, y) -> None:
        self._parts.append(
            f"<circle cx='{x}' cy='{y}' r='7' fill='{EVENTS}' "
            f"stroke='white' stroke-width='1.5'/>"
        )

    def other_event(self, x, y) -> None:
        """A second kind of event."""
        self._parts.append(
            f"<path d='M{x} {y - 9} L{x + 9} {y} L{x} {y + 9} "
            f"L{x - 9} {y} z' fill='white' stroke='{EVENTS}' "
            f"stroke-width='2.5'/>"
        )

    def episode(self, x1, x2, y) -> None:
        self._parts.append(
            f"<rect x='{x1}' y='{y - 6}' width='{x2 - x1}' height='12' "
            f"rx='3' fill='{EPISODES}'/>"
        )

    def period(self, x1, x2, y) -> None:
        self._parts.append(
            f"<rect x='{x1}' y='{y - 15}' width='{x2 - x1}' height='30' "
            f"fill='{PERIODS}' fill-opacity='0.14'/>"
        )
        for x in (x1, x2):
            self._parts.append(
                f"<line x1='{x}' y1='{y - 15}' x2='{x}' y2='{y + 15}' "
                f"stroke='{PERIODS}' stroke-width='2.5'/>"
            )

    # ── Saving ────────────────────────────────────────────────────────────

    def save(self, path: Path) -> None:
        """Save as SVG, and as PNG if rsvg-convert is installed."""
        svg = path.with_suffix(".svg")
        svg.write_text("\n".join([*self._parts, "</svg>\n"]), "utf-8")
        print("saved", svg.name)
        if shutil.which("rsvg-convert") is None:
            print("no PNG: rsvg-convert is not installed")
            return
        png = path.with_suffix(".png")
        subprocess.run(
            ["rsvg-convert", "-w", str(2 * self._width), svg, "-o", png],
            check=True,
        )
        print("saved", png.name)
