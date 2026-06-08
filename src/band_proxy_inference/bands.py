"""Band table — caller-supplied boundaries + a pure value-to-band lookup.

A *band* is a half-open numeric range with an id and a label. The band table is
ordered highest-low-bound first, and the lookup returns the first band a value
falls into. There are **no hard-coded brackets** — every band is caller config
(directly, or loaded from a config object via :func:`bands_from_config`).

Each band is a 4-tuple ``(band_id, label, low, high)`` where ``high`` may be
``None`` for an open-topped band (matches every value ``>= low``).
"""
from __future__ import annotations

from typing import Any, List, Optional, Tuple

# A band: (band_id, label, low, high|None)
Band = Tuple[str, str, float, Optional[float]]

# Module-level default — empty; bands are always caller-supplied.
DEFAULT_BANDS: List[Band] = []


def band_from_value(
    value: float,
    bands: Optional[List[Band]] = None,
) -> Tuple[str, str]:
    """Map a numeric value to ``(band_id, label)`` via the active band table.

    When neither :data:`DEFAULT_BANDS` nor the ``bands`` parameter is populated,
    returns ``("", "")`` — there is no built-in fallback bracketing.
    """
    table = bands if bands is not None else DEFAULT_BANDS
    for band_id, label, low, high in table:
        if high is None and value >= low:
            return band_id, label
        if high is not None and low <= value < high:
            return band_id, label
    return ("", "")


def bands_from_config(config: Any) -> List[Band]:
    """Build a band table from a config object exposing accessor methods.

    This is an *optional* convenience for callers who keep band definitions in a
    structured config. The lookup itself (:func:`band_from_value`) never needs
    it — pass a plain list of :data:`Band` tuples instead.

    Priority:
      1. ``config.get_slabs()`` — entries with ``low``/``min`` and ``high``/``max``
         keys are treated as bands.
      2. ``config.get_groups()`` — entries with a ``band_thresholds`` mapping of
         ``{tier_name: {low, high}}`` are flattened into bands.

    Any accessor that is absent or raises is skipped; an empty list is returned
    when nothing interpretable is found.
    """
    out: List[Band] = []

    # 1) flat slab definitions
    try:
        slabs = config.get_slabs() or []
        for sl in slabs:
            low = sl.get("low")
            if low is None:
                low = sl.get("min")
            high = sl.get("high")
            if high is None:
                high = sl.get("max")
            if low is None and high is None:
                continue
            out.append((
                sl.get("id", ""),
                sl.get("label") or sl.get("name") or sl.get("id", ""),
                float(low) if low is not None else 0.0,
                float(high) if high is not None else None,
            ))
    except Exception:
        pass

    if out:
        return sorted(out, key=lambda b: -b[2])  # highest low-bound first

    # 2) grouped tier thresholds
    try:
        for g in config.get_groups() or []:
            thresholds = g.get("band_thresholds") or {}
            for tier_name, tier in thresholds.items():
                if not isinstance(tier, dict):
                    continue
                low = tier.get("low")
                high = tier.get("high")
                if low is None and high is None:
                    continue
                out.append((
                    f"{g.get('id', '')}_{tier_name}",
                    f"{g.get('label', g.get('id', ''))} {tier_name}",
                    float(low) if low is not None else 0.0,
                    float(high) if high is not None else None,
                ))
    except Exception:
        pass

    return sorted(out, key=lambda b: -b[2])
