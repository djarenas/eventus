"""
reports_utils.py
Checks for the reports classes. Each one raises an error that starts with
the error_prefix of the class that called it. At the end, a helper for
printing.
"""
from __future__ import annotations

import numbers


def validate_type(
    val, name: str, expected: type, error_prefix: str
) -> None:
    """Raise if val is not of the expected type."""
    if not isinstance(val, expected):
        raise TypeError(
            f"{error_prefix}: '{name}' must be of type "
            f"{expected.__name__}, got {type(val).__name__}"
        )


def validate_text(val, name: str, error_prefix: str) -> None:
    """Raise if val, the value of the field called name, is not text."""
    if not isinstance(val, str) or not val.strip():
        raise ValueError(
            f"{error_prefix}: '{name}' must be a non-empty string, "
            f"got {val!r}"
        )


def validate_count(val, name: str, error_prefix: str) -> None:
    """Raise if val is not a whole number, zero or more."""
    if isinstance(val, bool) or not isinstance(val, numbers.Integral):
        raise TypeError(
            f"{error_prefix}: '{name}' must be a whole number, "
            f"got {type(val).__name__} {val!r}"
        )
    if val < 0:
        raise ValueError(
            f"{error_prefix}: '{name}' must not be negative, got {val:,}"
        )


def validate_not_more(
    val: int, name: str, limit: int, limit_name: str, error_prefix: str
) -> None:
    """Raise if the count val is more than the count limit."""
    if val > limit:
        raise ValueError(
            f"{error_prefix}: '{name}' ({val:,}) must not be more than "
            f"'{limit_name}' ({limit:,})"
        )


def validate_same(
    val: int, name: str, other: int, other_name: str, error_prefix: str
) -> None:
    """Raise if the counts val and other are not the same."""
    if val != other:
        raise ValueError(
            f"{error_prefix}: '{name}' ({val:,}) must be the same as "
            f"'{other_name}' ({other:,})"
        )


def validate_mapping(val, name: str, error_prefix: str) -> None:
    """Raise if val is not a dictionary whose keys are text."""
    if not isinstance(val, dict):
        raise TypeError(
            f"{error_prefix}: '{name}' must be a dictionary, "
            f"got {type(val).__name__}"
        )
    for key in val:
        if not isinstance(key, str) or not key.strip():
            raise TypeError(
                f"{error_prefix}: the keys of '{name}' must be non-empty "
                f"strings, got {key!r}"
            )


def validate_reasons(
    reasons: dict[str, int], rows_affected: int, error_prefix: str
) -> None:
    """
    Raise if the counts per reason do not explain every affected row.

    A row counts under each reason it has, so the counts may add up to
    more than rows_affected, but never to less.
    """
    for reason, count in reasons.items():
        validate_not_more(
            count, reason, rows_affected, "rows_affected", error_prefix
        )
    total = sum(reasons.values())
    if total < rows_affected:
        raise ValueError(
            f"{error_prefix}: 'reasons' explain {total:,} row(s), but "
            f"{rows_affected:,} were affected. Every affected row needs a "
            f"reason."
        )


def format_percent(part: int, whole: int) -> str:
    """
    Write part as a percentage of whole, with one decimal.

    A few rows are never rounded to none, nor almost all to all: they are
    '<0.1%' and '>99.9%'. Empty if whole is zero.
    """
    if whole == 0:
        return ""
    percent = 100 * part / whole
    if 0 < percent < 0.1:
        return "<0.1%"
    if 99.9 < percent < 100:
        return ">99.9%"
    return f"{percent:.1f}%"
