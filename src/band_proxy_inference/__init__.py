"""band-proxy-inference — estimate a band from a direct metric or a proxy, with a reasoning chain.

Given an entity described by some signals, estimate which *band* it falls into:
use a **direct** metric when one is available, otherwise fall back to a **proxy**
metric scaled into the same units — and emit a step-by-step reasoning chain
explaining which gate fired and why. Band boundaries are entirely caller-supplied;
there is no built-in bracketing.

Public API::

    from band_proxy_inference import (
        BandInference, infer_band, GateResult,
        band_from_value, bands_from_config,
        GATE_DIRECT, GATE_PROXY, GATE_EMPTY,
    )

The package imports on bare Python 3.9 with no third-party dependencies. The
batch file-I/O helpers (``apply_band_to_file`` / ``apply_band_to_dir``) are pure
standard library too and are importable from ``band_proxy_inference.io``. See
``docs/API.md`` and ``examples/minimal`` for a runnable quickstart.
"""
from __future__ import annotations

from .bands import (
    DEFAULT_BANDS,
    Band,
    band_from_value,
    bands_from_config,
)
from .engine import (
    DEFAULT_DIRECT_SPREAD,
    DEFAULT_PROXY_SCALE_HIGH,
    DEFAULT_PROXY_SCALE_LOW,
    GATE_DIRECT,
    GATE_EMPTY,
    GATE_PROXY,
    BandInference,
    GateResult,
    infer_band,
)
from .extract import (
    parse_count_metric,
    parse_existing_metric,
    parse_range_metric,
    parse_scaled_metric,
)

__all__ = [
    "BandInference",
    "infer_band",
    "GateResult",
    "band_from_value",
    "bands_from_config",
    "Band",
    "DEFAULT_BANDS",
    "GATE_DIRECT",
    "GATE_PROXY",
    "GATE_EMPTY",
    "DEFAULT_PROXY_SCALE_LOW",
    "DEFAULT_PROXY_SCALE_HIGH",
    "DEFAULT_DIRECT_SPREAD",
    "parse_scaled_metric",
    "parse_range_metric",
    "parse_count_metric",
    "parse_existing_metric",
]

__version__ = "1.0.0"
