"""Band proxy-inference engine.

Estimate a band for an entity from a **direct** metric when one is available,
otherwise fall back to a **proxy** metric (scaled into the same units) — and
emit a reasoning chain explaining which gate fired and why.

Two surfaces:

* :class:`BandInference` — a small resolver bound to a band table. ``band(value)``
  / ``band_id(value)`` map a known numeric value straight to a band label/id.
* :func:`infer_band` — the full inference: given a *record* (signals + attributes),
  try the direct metric, fall back to a scaled proxy, and return a dict carrying
  the band, the gate that fired, a qualifier, and a step-by-step reasoning chain.

Everything here is pure standard library. The band table and the proxy-scaling
parameters are caller-supplied; the metric extractors are injectable seams (see
:mod:`band_proxy_inference.extract`).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, List, Optional, Tuple

from .bands import Band, band_from_value, bands_from_config
from .extract import (
    parse_existing_metric,
    parse_range_metric,
    parse_scaled_metric,
)

# Gate identifiers (generic — no domain vocabulary).
GATE_DIRECT = "G_Direct"
GATE_PROXY = "G_Proxy"
GATE_EMPTY = "G_Empty"

# Default proxy scaling: a proxy unit maps to a [low, high] metric range.
DEFAULT_PROXY_SCALE_LOW = 100_000.0
DEFAULT_PROXY_SCALE_HIGH = 300_000.0
# Width of the confidence range placed around a direct value (±20%).
DEFAULT_DIRECT_SPREAD = 0.2


@dataclass
class GateResult:
    """Result from a single inference gate."""
    gate_id: str
    fired: bool
    metric_estimate_low: Optional[float] = None
    metric_estimate_high: Optional[float] = None
    metric_midpoint: Optional[float] = None
    band_id: Optional[str] = None
    band_label: Optional[str] = None
    qualifier: str = "tentative"
    claim: str = ""
    grounds: str = ""
    warrant: str = ""
    rebuttal: str = ""


class BandInference:
    """Band resolver bound to a caller-supplied band table.

    Construct from an explicit list of bands, or from a structured config object
    via ``BandInference(config=...)`` (see :func:`bands_from_config`).
    """

    def __init__(self, bands: Optional[List[Band]] = None, config: Any = None):
        if bands is not None:
            self._bands: List[Band] = list(bands)
        elif config is not None:
            self._bands = bands_from_config(config)
        else:
            self._bands = []

    @property
    def bands(self) -> List[Band]:
        return self._bands

    def band(self, value: Optional[float]) -> str:
        """Return the band label for a value. ``""`` when no band matches."""
        if value is None:
            return ""
        try:
            v = float(value)
        except (TypeError, ValueError):
            return ""
        if not self._bands:
            return ""
        for _, label, low, high in self._bands:
            if high is None and v >= low:
                return label
            if high is not None and low <= v < high:
                return label
        return ""

    def band_id(self, value: Optional[float]) -> str:
        """Return the band id for a value. ``""`` when no band matches."""
        if value is None:
            return ""
        try:
            v = float(value)
        except (TypeError, ValueError):
            return ""
        if not self._bands:
            return ""
        for bid, _, low, high in self._bands:
            if high is None and v >= low:
                return bid
            if high is not None and low <= v < high:
                return bid
        return ""

    def _lookup(self, value: float) -> Tuple[str, str]:
        return band_from_value(value, self._bands)


def infer_band(
    record: dict,
    bands: Optional[List[Band]] = None,
    *,
    direct_extractor: Optional[Callable[[List[dict]], Optional[float]]] = None,
    proxy_extractor: Optional[Callable[[List[dict]], Optional[float]]] = None,
    existing_metric_field: str = "estimated_metric",
    proxy_scale_low: float = DEFAULT_PROXY_SCALE_LOW,
    proxy_scale_high: float = DEFAULT_PROXY_SCALE_HIGH,
    direct_spread: float = DEFAULT_DIRECT_SPREAD,
) -> dict:
    """Infer a band for a record, with a direct→proxy fallback and a reasoning chain.

    ``record`` is expected to look like::

        {"attributes": {...}, "signals": [{"source_id", "kind", "value"}, ...]}

    The direct gate fires when a direct metric is found (either pre-resolved in
    ``attributes`` or parsed out of the signals). Otherwise the proxy gate scales
    a proxy count into a ``[count*proxy_scale_low, count*proxy_scale_high]`` range
    and bands its midpoint. When neither yields a value, returns safe empty
    defaults — no built-in fallback bracketing.

    The ``band``/``band_id`` lookup uses the supplied ``bands`` (or
    :data:`~band_proxy_inference.bands.DEFAULT_BANDS` when omitted). Extractors
    are injectable via ``direct_extractor`` / ``proxy_extractor``.
    """
    attributes = record.get("attributes", {}) or {}
    signals = record.get("signals", []) or []
    signals_with_data = [s for s in signals if s.get("value") and str(s["value"]).strip()]

    def _band_lookup(v: float) -> Tuple[str, str]:
        return band_from_value(v, bands)

    # Try the direct metric first: pre-resolved attribute, then parsed signals.
    direct_val = parse_existing_metric(attributes, existing_metric_field)
    if not direct_val:
        if direct_extractor is not None:
            direct_val = direct_extractor(signals_with_data)
        else:
            direct_val = parse_scaled_metric(signals_with_data)

    band_id, band_label = ("", "")
    qualifier = "tentative"
    primary_gate = GATE_EMPTY
    est_low: Optional[float] = None
    est_high: Optional[float] = None
    midpoint: Optional[float] = direct_val

    if direct_val:
        band_id, band_label = _band_lookup(direct_val)
        qualifier = "probable"
        primary_gate = GATE_DIRECT
        est_low = direct_val * (1 - direct_spread)
        est_high = direct_val * (1 + direct_spread)
    else:
        # Proxy fallback.
        if proxy_extractor is not None:
            proxy = proxy_extractor(signals_with_data)
        else:
            proxy = parse_range_metric(signals_with_data)
        if proxy:
            lo = proxy * proxy_scale_low
            hi = proxy * proxy_scale_high
            mid = (lo + hi) // 2
            band_id, band_label = _band_lookup(mid)
            qualifier = "plausible"
            primary_gate = GATE_PROXY
            est_low = lo
            est_high = hi
            midpoint = mid

    chain = [{
        "gate_id": primary_gate,
        "fired": bool(band_id) or bool(midpoint),
        "band_id": band_id or None,
        "band_label": band_label or None,
        "qualifier": qualifier,
        "metric_range": (
            "{:,.0f}-{:,.0f}".format(est_low, est_high) if est_low and est_high else None
        ),
        "claim": (
            "Metric {:,.0f} -> {}".format(midpoint, band_label)
            if midpoint and band_label else "No band resolved"
        ),
        "grounds": "signals_with_data={}".format(len(signals_with_data)),
        "warrant": "Band mapping comes from caller-supplied band boundaries",
        "rebuttal": "Bands may be unconfigured when the caller is in starter mode",
    }]

    return {
        "band": band_id,
        "band_label": band_label,
        "metric_estimate_low": est_low or 0,
        "metric_estimate_high": est_high or (1_000_000 if not est_low else est_low * 1.5),
        "metric_midpoint": midpoint or 0,
        "primary_gate": primary_gate,
        "qualifier": qualifier,
        "reasoning_chain": chain,
    }
