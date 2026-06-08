# Architecture

`band-proxy-inference` is a small, dependency-free estimation library. The core
(band table + inference + extractors) does no I/O and is pure value logic; the
only filesystem access lives in the optional `io.py` batch helpers.

## Module map

| Module | Responsibility |
|--------|----------------|
| `band_proxy_inference/bands.py` | The band table type (`Band = (band_id, label, low, high)`) and the pure lookup `band_from_value()`. `bands_from_config()` builds a table from a structured config object (flat slabs or grouped thresholds). No I/O, no domain. |
| `band_proxy_inference/extract.py` | The default, **injectable** metric extractors: `parse_scaled_metric` (currency/magnitude-suffixed free text → base unit), `parse_range_metric` (range string → midpoint), `parse_count_metric` (largest integer count), `parse_existing_metric` (a pre-resolved value out of an attributes dict). Pure `re`; tag names are caller-overridable. |
| `band_proxy_inference/engine.py` | `BandInference` (a resolver bound to a band table — `band(v)` / `band_id(v)`), `GateResult` (a single gate's verdict + rationale fields), and `infer_band()` (the direct→proxy fallback that emits the reasoning chain). The proxy scaling factors and direct spread are caller params. |
| `band_proxy_inference/io.py` | **Optional** pure-stdlib batch helpers (`apply_band_to_file` / `apply_band_to_dir`) over JSON record files. Not needed by the engine; importable separately. |
| `band_proxy_inference/__init__.py` | Re-exports the public API and `__version__`. |

## Data flow

```
record {attributes, signals}
        │
        ▼
infer_band(record, bands, …)
        │
        ├─ direct metric?  (parse_existing_metric → direct_extractor)
        │        │ yes ─► band_from_value(direct)        ─► gate G_Direct, qualifier "probable"
        │        │                                          range = direct ± direct_spread
        │        └ no
        ├─ proxy metric?   (proxy_extractor → parse_range_metric)
        │        │ yes ─► scale to [count*low, count*high]
        │        │        band_from_value(midpoint)       ─► gate G_Proxy, qualifier "plausible"
        │        └ no  ─► gate G_Empty, qualifier "tentative"
        ▼
{band, band_label, metric_estimate_low/high, metric_midpoint,
 primary_gate, qualifier, reasoning_chain: [{claim, grounds, warrant, rebuttal, …}]}
```

## Seams (injection points)

| Seam | How to use it |
|------|----------------|
| **Band boundaries** | `BandInference(bands=[...])` or `infer_band(record, bands=[...])` — your `(id, label, low, high)` tuples. Omit to use the empty `DEFAULT_BANDS` (every lookup returns `""`). |
| **Band source** | `BandInference(config=cfg)` / `bands_from_config(cfg)` — build the table from a config object exposing `get_slabs()` / `get_groups()`. |
| **Direct metric extractor** | `infer_band(..., direct_extractor=fn)` — a `list[record] -> float | None` callable for your signal shape; defaults to `parse_scaled_metric`. |
| **Proxy metric extractor** | `infer_band(..., proxy_extractor=fn)` — likewise; defaults to `parse_range_metric`. |
| **Proxy scaling** | `infer_band(..., proxy_scale_low=, proxy_scale_high=)` — how one proxy unit maps to a `[low, high]` metric range. |
| **Direct spread** | `infer_band(..., direct_spread=0.2)` — the ± fraction placed around a direct value for its confidence range. |
| **Extractor tags** | The `parse_*` functions take a `tags=` argument — the source-record kinds/ids they recognise. |
| **Storage** | `io.py` is optional; replace it with a DB-backed reader/writer and keep calling `infer_band` on plain dicts. |
| Runtime dependencies | **None.** Pure standard library (`re`, `json`, `pathlib`, `dataclasses`, `collections`). |

## Design invariants

- **No hard-coded brackets** — every band is caller-supplied; with no bands, every lookup safely returns `""`.
- **Direct beats proxy** — a direct metric always wins; the proxy gate only fires when no direct value is found.
- **Confidence travels with the answer** — the firing gate id and the qualifier (`probable` / `plausible` / `tentative`) are part of the result, so a measured tier is never confused with an inferred one.
- **Every inference is explained** — `infer_band` always returns a reasoning chain (claim / grounds / warrant / rebuttal), even for the empty case.
- **Domain-neutral** — no field name, constant, or default references any specific product, industry, or vendor.
