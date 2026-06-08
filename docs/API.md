# API reference

```python
from band_proxy_inference import (
    BandInference, infer_band, GateResult,
    band_from_value, bands_from_config, Band, DEFAULT_BANDS,
    GATE_DIRECT, GATE_PROXY, GATE_EMPTY,
    DEFAULT_PROXY_SCALE_LOW, DEFAULT_PROXY_SCALE_HIGH, DEFAULT_DIRECT_SPREAD,
    parse_scaled_metric, parse_range_metric, parse_count_metric, parse_existing_metric,
)
# optional batch helpers:
from band_proxy_inference.io import apply_band_to_file, apply_band_to_dir
```

## Types

`Band = tuple[str, str, float, float | None]` — `(band_id, label, low, high)`. A
`high` of `None` means an open-topped band (matches every value `>= low`). Tables
are conventionally ordered highest-`low` first; the lookup returns the first match.

`DEFAULT_BANDS == []` — the module-level fallback. With no bands, every lookup returns `""`.

## `band_from_value(value, bands=None) -> (band_id, label)`

Pure lookup. Returns the first band `value` falls into (`high is None and value >= low`,
or `low <= value < high`). When `bands` is omitted it uses `DEFAULT_BANDS`; returns
`("", "")` on no match.

## `bands_from_config(config) -> list[Band]`

Convenience builder from a structured config object. Priority: (1) `config.get_slabs()`
— entries with `low`/`min` and `high`/`max` keys; else (2) `config.get_groups()` —
entries with a `band_thresholds` mapping of `{tier_name: {low, high}}`. Missing or
raising accessors are skipped. Result is sorted highest-`low` first.

## `BandInference`

```python
BandInference(bands: list[Band] | None = None, config=None)
```

A resolver bound to a band table. Provide `bands` directly, or `config=` to build via
`bands_from_config`. With neither, the table is empty.

| Member | Returns |
|--------|---------|
| `bands` *(property)* | the bound band table |
| `band(value) -> str` | band **label** for a value; `""` if `value is None`, unparseable, or unmatched |
| `band_id(value) -> str` | band **id** for a value; same empty rules |

## `GateResult`

Dataclass capturing one gate's verdict and rationale: `gate_id`, `fired`,
`metric_estimate_low`, `metric_estimate_high`, `metric_midpoint`, `band_id`,
`band_label`, `qualifier` (default `"tentative"`), and the four rationale fields
`claim` / `grounds` / `warrant` / `rebuttal`.

## `infer_band(record, bands=None, *, direct_extractor=None, proxy_extractor=None, existing_metric_field="estimated_metric", proxy_scale_low=100_000, proxy_scale_high=300_000, direct_spread=0.2) -> dict`

The direct→proxy inference.

`record` looks like `{"attributes": {...}, "signals": [{"source_id", "kind", "value"}, ...]}`.
Signals with empty `value` are dropped before extraction.

Resolution order:
1. **Direct** — `parse_existing_metric(attributes, existing_metric_field)`, then
   `direct_extractor(signals)` (default `parse_scaled_metric`). If found → gate
   `GATE_DIRECT` (`"G_Direct"`), qualifier `"probable"`, range `value ± direct_spread`.
2. **Proxy** — else `proxy_extractor(signals)` (default `parse_range_metric`). If found →
   scale to `[count*proxy_scale_low, count*proxy_scale_high]`, band the midpoint, gate
   `GATE_PROXY` (`"G_Proxy"`), qualifier `"plausible"`.
3. **Empty** — else gate `GATE_EMPTY` (`"G_Empty"`), qualifier `"tentative"`, band `""`.

Returns a dict with keys: `band`, `band_label`, `metric_estimate_low`,
`metric_estimate_high`, `metric_midpoint`, `primary_gate`, `qualifier`, and
`reasoning_chain` (a one-element list of a step dict carrying `gate_id`, `fired`,
`band_id`, `band_label`, `qualifier`, `metric_range`, `claim`, `grounds`, `warrant`,
`rebuttal`).

## Extractors (injectable, pure `re`)

Each takes a list of signal dicts and a `tags=` set of recognised record `kind`/`source_id`
values, returning a number or `None`.

| Function | Extracts |
|----------|----------|
| `parse_scaled_metric(records, tags=("direct_metric",))` | a scaled figure from free text (`k`/`M`/`B` suffixes, currency separators) → base unit `float` |
| `parse_range_metric(records, tags=("proxy_range",))` | midpoint of a `"50-200"` range string, or a bare integer → `int` |
| `parse_count_metric(records, tags=("proxy_count",))` | the largest plain integer count (`"4"`, `"at least 6"`, `"5 sites"`) → `int` |
| `parse_existing_metric(attributes, field="estimated_metric")` | a pre-resolved value out of an attributes dict (bare value or `{"outcome": ...}`); `None` for placeholders |

## `band_proxy_inference.io` (optional, pure stdlib)

| Function | Behaviour |
|----------|-----------|
| `apply_band_to_file(filepath, bands=None) -> dict` | load a record JSON, `infer_band`, write band fields back under the record's `attributes`, return a `{name, band, label, midpoint, gate, qualifier}` summary |
| `apply_band_to_dir(directory, bands=None, glob_pattern="*_record.json") -> dict` | run the above over every matching file; return totals + `band_distribution` + `gate_distribution` + per-file `results` |
