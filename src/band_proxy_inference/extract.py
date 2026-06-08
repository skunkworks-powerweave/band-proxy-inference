"""Metric extractors — pull a direct or proxy metric out of source records.

A *source record* is a small dict like::

    {"source_id": "...", "kind": "...", "value": "<free text or number>"}

Extractors scan a list of such records and return a number (or ``None``). They
are the **injectable seams** of the engine: the defaults below understand a few
common free-text shapes (currency-like figures, range strings, integer counts),
keyed off caller-supplied tag sets — but you can pass your own
``direct_extractor`` / ``proxy_extractor`` callables to
:class:`~band_proxy_inference.engine.BandInference` for any record shape.

All parsing here is pure standard library (``re``) and domain-neutral; the
default tag names (``"direct_metric"`` / ``"proxy_count"`` / ``"proxy_range"``)
are just conventions you can override.
"""
from __future__ import annotations

import re
from typing import List, Optional

# Default tags the built-in extractors recognise. Override per-call.
DEFAULT_DIRECT_TAGS = ("direct_metric",)
DEFAULT_PROXY_COUNT_TAGS = ("proxy_count",)
DEFAULT_PROXY_RANGE_TAGS = ("proxy_range",)


def _matches(record: dict, tags) -> bool:
    """True when a record's kind/source_id names one of ``tags``."""
    kind = str(record.get("kind", ""))
    sid = str(record.get("source_id", "")).lower()
    if kind in tags:
        return True
    return any(t.lower() in sid for t in tags)


def parse_range_metric(
    records: List[dict],
    tags=DEFAULT_PROXY_RANGE_TAGS,
) -> Optional[int]:
    """Extract a midpoint from a range-style proxy value (e.g. ``"50-200"``).

    A bare integer string also matches and is returned as-is.
    """
    for s in records:
        if not _matches(s, tags):
            continue
        sv = str(s.get("value", ""))
        if not sv.strip():
            continue
        m = re.search(r"(\d{1,6})\s*[-–]\s*(\d{1,6})", sv)
        if m:
            return (int(m.group(1)) + int(m.group(2))) // 2
        m = re.search(r"^(\d{1,6})$", sv.strip())
        if m:
            return int(m.group(1))
    return None


def parse_count_metric(
    records: List[dict],
    tags=DEFAULT_PROXY_COUNT_TAGS,
) -> Optional[int]:
    """Extract the largest plain integer count from count-style proxy records."""
    best = 0
    for s in records:
        if not _matches(s, tags):
            continue
        sv = str(s.get("value", ""))
        if not sv.strip():
            continue
        m = re.search(r"^(\d{1,3})$", sv.strip())
        if m:
            best = max(best, int(m.group(1)))
            continue
        m = re.search(r"at least (\d+)", sv.lower())
        if m:
            best = max(best, int(m.group(1)))
            continue
        m = re.search(r"(\d+)\s+(?:unit|site|location|node|item)", sv.lower())
        if m:
            best = max(best, int(m.group(1)))
    return best if best > 0 else None


def parse_scaled_metric(
    records: List[dict],
    tags=DEFAULT_DIRECT_TAGS,
) -> Optional[float]:
    """Extract a scaled numeric figure from free-text direct-metric records.

    Understands magnitude suffixes (``k``/``thousand``, ``M``/``million``,
    ``B``/``billion``) and currency-style separators, returning the value scaled
    to its base unit. Order of checks is most-specific suffix first.
    """
    for s in records:
        if not _matches(s, tags):
            continue
        sv = str(s.get("value", ""))
        if not sv.strip():
            continue
        m = re.search(r"\$\s?([\d,]+(?:\.\d+)?)\s*(?:million|M\b)", sv, re.IGNORECASE)
        if m:
            return float(m.group(1).replace(",", "")) * 1_000_000
        m = re.search(r"\$\s?([\d,.]+)\s*(?:billion|B\b)", sv, re.IGNORECASE)
        if m:
            return float(m.group(1).replace(",", "")) * 1_000_000_000
        m = re.search(r"(?:\$|USD)\s?([\d,]+)", sv)
        if m:
            val_str = m.group(1).replace(",", "")
            if len(val_str) >= 4:
                return float(val_str)
        m = re.search(r"metric[^$]*\$\s?([\d,.]+)\s*[MmBb]", sv)
        if m:
            multiplier = 1_000_000_000 if sv[m.end() - 1].lower() == "b" else 1_000_000
            return float(m.group(1).replace(",", "")) * multiplier
        m = re.search(r"\$\s?([\d,]+(?:\.\d+)?)\s*(?:k|thousand)", sv, re.IGNORECASE)
        if m:
            return float(m.group(1).replace(",", "")) * 1_000
        m = re.search(r"(?:metric|total)[^\d]*(\d[\d,]{5,})", sv, re.IGNORECASE)
        if m:
            return float(m.group(1).replace(",", ""))
    return None


def parse_existing_metric(attributes: dict, field: str = "estimated_metric") -> Optional[float]:
    """Read an already-resolved metric out of an attributes mapping, if present.

    Accepts either a bare value under ``field`` or a ``{"outcome": <value>}``
    sub-dict; returns ``None`` for empty / placeholder values.
    """
    raw = attributes.get(field, {})
    if isinstance(raw, dict):
        outcome = raw.get("outcome", "")
    else:
        outcome = str(raw) if raw else ""
    if not outcome or str(outcome).lower() in ("", "unknown", "none", "n/a"):
        return None
    try:
        return float(re.sub(r"[,$\s]", "", str(outcome)))
    except (ValueError, TypeError):
        return None
