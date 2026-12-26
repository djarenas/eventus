"""
contracts.py
What every part of eventus agrees on.
"""
from __future__ import annotations

DATE_FORMATS: dict[str, str] = {
    "day":    "%Y-%m-%d",
    "hour":   "%Y-%m-%d %H:00",
    "minute": "%Y-%m-%d %H:%M",
    "second": "%Y-%m-%d %H:%M:%S",
}
"""How a date is written at each time_resolution, coarsest first.

The keys are the only valid values of ``time_resolution``.
"""
